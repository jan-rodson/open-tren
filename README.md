# Open Tren 🚄

Dashboard de puntualidad ferroviaria en España. Captura datos de Renfe
(GTFS-RT, avisos y GTFS estático), los guarda en PostgreSQL y los muestra en un
dashboard interactivo.

Todo el proyecto —dashboard, ingesta y base de datos— se despliega con un solo
`docker compose up`, en tu equipo o en un [servidor público](./docs/despliegue.md).

## Qué incluye

- **`frontend/`**: dashboard React + Vite + Tailwind servido por nginx.
- **`src/` + `scripts/`**: ingesta en Python que descarga Renfe cada
  minuto, asigna cada tren a su día de servicio y escribe en la base.
- **`supabase/` + `deploy/`**: esquema versionado y configuración de la base
  (el PostgreSQL de Supabase), de las copias y de HTTPS.
- **Servidor MCP** (`src/servidor_mcp/`): consulta de los datos, con gráficos, desde asistentes como
  Claude ([cómo conectarlo](./docs/mcp.md)).
- **`compose.yaml`**: front, ingesta programada, migraciones automáticas, base de datos con su
  API REST, servidor MCP y copias diarias, todo en un stack.

## Arranque rápido

Requisitos: Docker (con Compose v2) o Podman con el CLI de Docker, y Python 3
para generar el `.env`.

```bash
# 1. Generar .env con contraseñas, JWT_SECRET y claves anónima/servicio
#    (no pisa un .env existente; usa --force para regenerarlo)
make gen-env

# 2. Levantar todo: base de datos, migraciones, ingesta y front
make up

# 3. Abrir el dashboard
#    http://localhost:8080
```

La base empieza vacía y se va llenando con los trenes de hoy. Para probarlo ya con algo de histórico,
`make ejemplo` carga una semana de datos ([qué son](./CONTRIBUTING.md#datos-de-ejemplo)). No lo uses si
vas a guardar datos de verdad.

La primera vez `migrate` aplica el esquema y termina; `ingest` arranca y hace
una captura inicial (si `EJECUTAR_AL_ARRANCAR=true`, por defecto) antes de
seguir con su calendario: posiciones cada 30 s, retrasos cada minuto, avisos cada
60 min y GTFS estático a las 03:20 (hora de Madrid).

- **Front:** <http://localhost:8080> (configurable con `FRONTEND_PORT`).
- **Agentes (MCP):** <http://localhost:8080/mcp>. Con Claude Code:
  `claude mcp add --transport http open-tren http://localhost:8080/mcp`.
- **API completa**, para desarrollo y cargas manuales: <http://localhost:8000> (configurable
  con `API_PORT`). Solo se ve desde el propio equipo.
- **Consola SQL:** `make psql`.
- **Copias:** una al día en `./copias`; `make copia` la hace en el momento y
  `make restaurar COPIA=copias/<fichero>` la recupera.
- **Histórico:** cada día se publica en las
  [releases](https://github.com/jan-rodson/open-tren/releases), en CSV. `make historico` carga los días que
  le falten a tu base; no lo mezcles con los datos de ejemplo.

Para parar sin perder datos: `docker compose down`. Para borrar también los
volúmenes (¡se pierden los datos!): `docker compose down -v`.

## Desarrollo local

```bash
make install        # uv sync + npm ci
make test           # pytest
make lint           # ruff + basedpyright
make test-frontend  # vitest
make lint-frontend  # tsc + eslint
make check          # todo lo anterior
```

Para el front en desarrollo (`cd frontend && npm run dev`,
<http://localhost:5173>) crea `frontend/.env.local` con la URL y la
`ANON_KEY` del `.env` generado:

```bash
VITE_SUPABASE_URL=http://localhost:8000
VITE_SUPABASE_PUBLISHABLE_KEY=<valor de ANON_KEY en .env>
```

## Cómo funciona

```
Renfe (GTFS-RT, avisos, GTFS) ──▶ fetchers ──▶ processors ──▶ PostgreSQL + PostgREST
                                                                          │
Navegador ◀── nginx: dashboard y API de solo lectura, con límite y caché ◀┘
```

- **Ingesta programada** (`src/pipeline/scheduler.py`, contenedor `ingest`):
  - **Tiempo real:** descarga GTFS-RT y llama a la función SQL
    `actualizar_delays`, que decide a qué día de servicio corresponde cada tren,
    actualiza su retraso y guarda cada cambio en `observaciones`. Si un tren
    desaparece del feed antes de llegar y sigue sin aparecer 10 minutos después, su
    retraso vuelve a 0. Las cancelaciones se guardan aparte y no cuentan como trenes
    puntuales.
  - **Posiciones:** guarda la última posición de cada tren en circulación.
  - **Avisos:** descarga las incidencias de Renfe y guarda snapshots.
  - **GTFS estático:** descarga el ZIP y carga rutas, paradas, circulaciones y
    horarios de hoy y los próximos `GTFS_DIAS_FUTUROS` días (7 por defecto).
  - **Recuperación de huecos:** si la ingesta ha estado parada, aplica las capturas
    que GitHub Actions guarda en la rama `capturas` (ver más abajo).
- **Base de datos:** `rutas`, `paradas`, `circulaciones`, `horarios`,
  `observaciones` (histórico de retrasos) y `posiciones`, con RLS activo.
  `anon` solo puede leer; la escritura queda reservada a `service_role`, que
  únicamente usa la ingesta.
- **Frontend:** lee de la API REST con la clave pública, en la misma dirección que la web, así
  que la misma imagen sirve para cualquier dominio. La clave se inyecta al arrancar en
  `/env.js` (`window.__ENV__`).
- **Hacia fuera solo se lee:** nginx rechaza cualquier escritura que llegue por la web, aunque
  lleve la clave de servicio, y limita las peticiones de cada visitante
  ([ADR-018](./docs/steering/decisiones.md)).
- **Indicadores y gráficos:** solo cuentan los trenes de los que Renfe informa
  ([por qué faltan algunos](docs/investigacion/trenes-sin-datos.md)).
- **Búsqueda:** por número de tren (cualquiera de los que se venden para el mismo tren), por
  tipo o por dos estaciones cualesquiera del recorrido, aunque no sean la primera y la
  última. Las horas, el retraso y el mapa son los de ese trayecto.
- **Mapa:** sigue los mismos filtros. Las líneas son el retraso medio de cada tramo en el
  periodo elegido y los puntos, los trenes que circulan ahora. Al lado está la lista de
  trenes; al elegir uno se ve su recorrido por la vía real, con el retraso en cada tramo y
  en cada parada. Los trazados (`frontend/public/trazados.json`) se calculan con
  `scripts/generar_trazados.py` a partir de OpenStreetMap.
- **Informes y gráficos a medida:** se piden a un asistente conectado por MCP, y cada gráfico tiene su
  enlace ([ADR-020](./docs/steering/decisiones.md)).

## Variables de entorno

`.env.example` documenta todas las variables del despliegue. Las más relevantes:

| Variable | Descripción |
| --- | --- |
| `FRONTEND_PORT` | Puerto publicado del dashboard (8080). |
| `API_PORT` | Puerto de la API completa (8000), solo accesible desde el propio equipo. |
| `COMPOSE_PROFILES`, `DOMINIO` | `produccion` y el dominio, para publicarlo con HTTPS. |
| `COPIAS_DESTINO` | Dónde guardar las copias fuera del equipo, en formato de rclone. |
| `PING_INGESTA_URL`, `PING_COPIAS_URL` | Direcciones a las que se llama mientras todo funciona. |
| `POSTGRES_PASSWORD`, `JWT_SECRET`, `ANON_KEY`, `SERVICE_ROLE_KEY` | Generadas por `make gen-env`. |
| `EJECUTAR_AL_ARRANCAR` | Si la ingesta hace una captura completa al arrancar (`true`). |
| `INTERVALO_TIEMPO_REAL_SEGUNDOS` | Frecuencia de captura de retrasos (60). |
| `INTERVALO_POSICIONES_SEGUNDOS` | Frecuencia de captura de posiciones (30). |
| `INTERVALO_SNAPSHOT_MINUTOS` | Cada cuánto se guarda en disco una copia del GTFS-RT (15). |
| `INTERVALO_AVISOS_MINUTOS` | Frecuencia de captura de avisos (60). |
| `GTFS_HORA`, `GTFS_DIAS_FUTUROS` | Hora local de Madrid de la carga GTFS (03:20) y días a cargar (7). |
| `CAPTURAS_REPO` | Repositorio con la rama `capturas` para rellenar huecos; vacío, no se usa. |

Para publicarlo en un servidor con dominio, HTTPS, copias externas y avisos:
[guía de despliegue](./docs/despliegue.md).

## Captura continua

El feed de Renfe no tiene histórico: lo que no se captura en el momento se pierde. Lo
ideal es que el stack corra en un equipo siempre encendido. Mientras no sea así:

- **Al reiniciar el equipo** Docker vuelve a arrancar los contenedores solo. Con Podman
  sin root hay que activarlo una vez: `systemctl --user enable podman-restart.service`
  (arranca al iniciar sesión; con `loginctl enable-linger`, al encender).
- **Con el equipo suspendido o apagado**, el workflow
  [`captura.yml`](.github/workflows/captura.yml) guarda los retrasos en la rama
  `capturas`. Al volver, la ingesta los aplica (hasta 7 días atrás). Tienen menos detalle:
  GitHub ejecuta las tareas programadas cuando puede, a menudo cada 30-60 minutos.

Para huecos más largos o para cargar un histórico propio, con el `.env` listo:

```bash
git clone --branch capturas --single-branch https://github.com/jan-rodson/open-tren capturas
uv run python scripts/importar_capturas.py capturas --gtfs capturas/gtfs/*.zip
```

## Base de datos y migraciones

El esquema vive en `supabase/migrations/`. El servicio `migrate` aplica las
migraciones pendientes al arrancar y registra las aplicadas en
`supabase_migrations.schema_migrations`. Para añadir un cambio de esquema, crea
una migración nueva; no edites la base a mano.

## Documentación

- [Cómo colaborar](./CONTRIBUTING.md)
- [Publicar en un servidor](./docs/despliegue.md)
- [Consultar desde un agente (MCP)](./docs/mcp.md)
- [Arquitectura](./docs/steering/arquitectura.md)
- [Decisiones técnicas](./docs/steering/decisiones.md)
- [Convenciones de estilo](./docs/steering/convenciones-estilo.md)
- [Testing](./docs/steering/testing.md)
- [Pendiente](./TODO.md)
- [Histórico](./docs/historico/): la consolidación, las primeras fases y el plan original

## Licencia

- Código: [MIT](./LICENSE)
- Datos: CC-BY-4.0 (Renfe)
- Trazados y mapa base: © colaboradores de OpenStreetMap
  ([ODbL](https://www.openstreetmap.org/copyright))

---

*Proyecto independiente sin afiliación oficial con Renfe.*
