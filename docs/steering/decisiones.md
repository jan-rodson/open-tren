# Steering: Decisiones Técnicas (ADRs)

Architecture Decision Records para Open Tren.

## ADR-001: Uso de uv en lugar de pip

**Contexto**: Necesitamos un gestor de dependencias rápido y moderno.

**Decisión**: Usar `uv` (de Astral) en lugar de pip.

**Justificación**:

- Instalación 10-100x más rápida
- Resolución de dependencias más eficiente
- Compatible con pyproject.toml
- Mejor para CI/CD

**Consecuencias**:

- Los desarrolladores necesitan instalar uv
- Comandos ligeramente diferentes (`uv run` vs `python`)

---

## ADR-002: Fetchers con tipos genéricos

**Contexto**: `FetcherResult.data` tenía tipo `bytes | dict | list`, causando errores LSP.

**Decisión**: Usar `FetcherResult[T]` con `TypeVar`.

**Implementación**:

```python
T = TypeVar("T", bytes, dict[str, Any], list[Any])

@dataclass(frozen=True)
class FetcherResult(Generic[T]):
    data: T

class GtfsRtFetcher(BaseFetcher[dict[str, Any]]):
    async def fetch(self) -> FetcherResult[dict[str, Any]]: ...
```

**Ventajas**:

- Type safety en tiempo de compilación
- basedpyright detecta errores de tipo
- Cada fetcher expone su tipo concreto

---

## ADR-003: Cada fetcher crea su propio FetcherResult

**Contexto**: El método `FetcherResult.from_response()` causaba problemas de tipos.

**Decisión**: Cada fetcher crea directamente el `FetcherResult` en su método `fetch()`.

**Ventajas**:

- Control total sobre el tipo de datos
- Sin métodos helper genéricos problemáticos
- Más explícito y claro

---

## ADR-004: Type checking con basedpyright

**Contexto**: Necesitamos detectar errores de tipo antes de producción.

**Decisión**: Usar basedpyright con modo estricto en `src/`.

**Configuración**:

```toml
[tool.pyright]
include = ["src", "tests", "scripts"]
pythonVersion = "3.12"
typeCheckingMode = "strict"
```

Los tests y scripts tienen reglas más laxas (ver `pyproject.toml`).

**Fecha**: 15 de febrero de 2026

---

## ADR-005: User-Agent como parámetro obligatorio

**Contexto**: Los fetchers tenían `user_agent` opcional con valor por defecto hardcodeado en `__init__`, lo que creaba inconsistencias.

**Decisión**: Hacer `user_agent` parámetro obligatorio en `__init__` de `BaseFetcher`.

**Justificación**:

- Evita hardcoding del user agent en múltiples lugares
- Permite testing con user agents específicos (fixture `test_user_agent`)
- Facilita cambios globales del user agent desde `src/config.py`
- Promueve consistencia con buenas prácticas de configuración externa

**Consecuencias**:

- Todos los fetchers requieren `user_agent` explícito al instanciarse
- Scripts deben importar `DEFAULT_USER_AGENT` de `config.py`
- Tests usan fixture `test_user_agent` para aislamiento

**Fecha**: 15 de febrero de 2026
**Commit**: a605553

---

## ADR-006: Monorepo con el frontend traído de Lovable

**Contexto**: El proyecto estaba repartido entre `open-tren` (Python),
`opentren` (dashboard React generado con Lovable) y un worktree con un
dashboard en Streamlit.

**Decisión**: Unificar todo en `open-tren`. El historial de `opentren` se
integró en `frontend/` con `git subtree`. El chat con IA, la importación CSV y
el resumen IA del PDF se eliminaron: dependían de servicios externos, abrían
escritura en la base o no eran necesarios. La importación CSV se sustituye por
la ingesta automática.

**Consecuencias**:

- Un solo `git clone` contiene dashboard, ingesta y esquema.
- El PDF se calcula en el navegador con los datos ya cargados.
- Front y back se versionan y evolucionan juntos.

**Fecha**: 21 de diciembre de 2026

---

## ADR-007: Supabase auto-alojado en el mismo compose

**Contexto**: El proyecto Supabase en la nube usado para desarrollo dejó de
resolver y la consigna es desplegar todo con `docker compose up`.

**Decisión**: Levantar Supabase auto-alojado (tag v1.26.08) en el mismo
`compose.yaml`, sin edge functions, con los datos en volúmenes con nombre y la
configuración de Kong/PostgreSQL en `deploy/supabase/volumes/`. Añadir
`psycopg[binary]` para aplicar migraciones directamente contra PostgreSQL. La
configuración del frontend se inyecta en tiempo de ejecución como `/env.js`
(`window.__ENV__`) para no cocer URLs en la imagen.

**Consecuencias**:

- `docker compose up -d` levanta front, ingesta, base y API sin pasos manuales.
- Las migraciones (`supabase/migrations/*.sql`) se aplican solas en el servicio
  `migrate` y se registran en `supabase_migrations.schema_migrations`.
- Las claves del `.env` se generan con `scripts/gen_env.py`; no se commitean.
- El entorno local ya no depende de un proyecto externo.

**Fecha**: 21 de diciembre de 2026

---

## ADR-008: Esquema limpio con RLS y función `actualizar_delays`

**Contexto**: El esquema anterior tenía políticas de escritura abiertas y la
ingesta hacía upsert de actualizaciones que podían crear filas inexistentes.
Además, el feed GTFS-RT de Renfe publica servicios ya finalizados, que si se
aplican tal cual dejan retrasos falsos.

**Decisión**:

- Una sola migración base (`20261221120000_init.sql`) con `rutas` y
  `circulaciones`.
- RLS activo: solo política `SELECT` para `anon` y `authenticated`; ninguna de
  escritura. La ingesta usa `service_role`.
- Función SQL `actualizar_delays(jsonb)` que solo actualiza filas existentes y
  no reescribe retrasos sin cambios (`is distinct from`), con `EXECUTE`
  revocado a `public`, `anon` y `authenticated`.
- `filtrar_vigentes()` en `src/processors/gtfs_rt.py` descarta las
  actualizaciones de servicios finalizados; justificación en
  `docs/investigacion/informe-gtfs-rt-renfe.md`.

**Consecuencias**:

- El navegador solo puede leer; no hay escritura abierta.
- Un `trip_id` desconocido nunca crea una fila vacía.
- Menos escrituras innecesarias y sin retrasos de servicios pasados.

**Fecha**: 21 de diciembre de 2026

---

## ADR-009: Viajes ausentes del feed y métricas solo de trenes que han salido

**Contexto**: El GTFS-RT de Renfe solo publica trenes con retraso o incidencia.
Un tren que recupera la puntualidad desaparece del feed y conservaba para siempre
su último retraso; pero los que terminan también desaparecen. Además, la base
contiene los viajes de los próximos siete días con retraso 0, y el dashboard los
contaba como trenes puntuales.

**Decisión**:

- Tras cada captura en vivo, `reiniciar_delays_ausentes(text[], timestamptz)` pone
  a 0 los viajes ausentes que **aún no han alcanzado su llegada programada**. Los
  ausentes después de esa hora conservan el último retraso conocido.
  (Desde ADR-010 hacen falta dos ausencias seguidas.)
- No se reinicia nada si el feed llega sin viajes (se trata como un fallo de Renfe)
  ni al reprocesar un snapshot antiguo.
- El dashboard y el PDF solo cuentan trenes cuya salida programada ya ha pasado, en
  hora de Madrid. Sin fecha final elegida, la consulta acaba hoy. La tabla muestra
  los que no han salido como «Programado».
- `anon` y `authenticated` solo tienen el privilegio `SELECT`: RLS no protege
  `TRUNCATE`.

**Consecuencias**:

- Un tren que se recupera después de su llegada programada conserva un retraso que
  puede ser algo mayor que el real: el feed no permite distinguirlo.
- Si un viaje falta en una captura y vuelve en la siguiente, recupera su retraso.

**Fecha**: 21 de diciembre de 2026

---

## ADR-010: Cancelaciones como estado propio y dos ausencias para reiniciar

**Contexto**: Los trenes cancelados llegan en el GTFS-RT como `CANCELED` sin
retraso, se guardaban con retraso 0 y contaban como puntuales (21 en una sola
captura del 21 de diciembre). Además, un feed incompleto bastaba para borrar los
retrasos de todos los trenes que faltaran en él.

**Decisión**:

- `circulaciones.cancelado` guarda la cancelación. Si el feed trae a la vez el
  retraso y la cancelación de un viaje, gana la cancelación. Que un cancelado
  desaparezca del feed no lo reactiva; que reaparezca como `SCHEDULED`, sí.
- Los cancelados no entran en las métricas de puntualidad, los gráficos ni el top 10
  del PDF. Se muestran aparte: indicador «Cancelados», etiqueta en la tabla y una
  frase en el PDF.
- El retraso de un viaje ausente se pone a 0 en la **segunda captura seguida** en la
  que falta. La primera, que debe ocurrir antes de su llegada programada, solo se
  anota en `circulaciones.ausente_desde`.
- El dashboard recarga los datos cada 5 minutos con la página abierta.

**Consecuencias**:

- Un tren recuperado tarda una captura más (15 minutos) en verse puntual.
- Dos feeds incompletos seguidos aún podrían borrar un retraso real; vuelve en cuanto
  el tren reaparece en el feed.

**Fecha**: 22 de diciembre de 2026
