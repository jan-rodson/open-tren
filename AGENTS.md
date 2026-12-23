# AGENTS.md - Open Tren

**Instrucciones para asistentes AI trabajando en Open Tren.**

## Contexto Rápido

Open Tren captura datos de puntualidad ferroviaria de Renfe (GTFS-RT, avisos y
GTFS estático), los guarda en PostgreSQL y los muestra en un dashboard React con
un mapa de trenes en vivo.
Todo el proyecto vive en este repo y se despliega con un solo
`docker compose up`: frontend, ingesta programada y base de datos (PostgreSQL y PostgREST).

## Comandos

```bash
# Dependencias
uv sync
cd frontend && npm ci

# Tests
uv run pytest tests/ -v                 # Tests Python
cd frontend && npm test                 # Tests frontend (vitest)

# Calidad
uv run ruff check .                     # Linting Python
uv run ruff check . --fix               # Auto-fix
uv run ruff format .                    # Formatear
uv run basedpyright                     # Tipado estricto (src/)
cd frontend && npm run typecheck        # tsc
cd frontend && npm run lint             # eslint
cd frontend && npm run build            # build de producción

# Atajos
make check                              # Todo lo anterior
make up                                 # Levantar el stack completo
make gen-env                            # Crear .env con claves generadas
make historico                          # Cargar los días publicados en GitHub que falten
make psql                               # Consola SQL de la base
make copia                              # Copia de la base en ./copias (make restaurar COPIA=...)

# Sueltos
docker compose run --rm --build migrate     # Aplicar migraciones (make up ya lo hace)
uv run python -m src.servidor_mcp.servidor  # Servidor MCP en el puerto 8000 (API_URL)

# Regenerar los trazados del mapa (descarga 1,5 GB de OpenStreetMap)
uv run --with osmium python -m scripts.generar_trazados --gtfs <zips>
```

## Estructura Rápida

```
open-tren/
├── compose.yaml          # Stack completo: front, ingesta, base, MCP, copias y HTTPS
├── Dockerfile            # Imagen Python (ingesta, migraciones y servidor MCP)
├── .env.example          # Plantilla de variables del compose
├── frontend/             # Dashboard React/Vite
│   ├── Dockerfile        # Build Node + nginx
│   ├── nginx.conf        # Web, API pública de solo lectura (80) y API interna (8000)
│   └── docker-entrypoint.d/40-envjs.sh  # Inyecta window.__ENV__
├── supabase/
│   ├── config.toml
│   └── migrations/       # Esquema versionado
├── .railway/             # Servicios en Railway
├── deploy/
│   ├── Caddyfile         # HTTPS en el servidor (perfil `produccion`)
│   ├── copias/           # Copia diaria de la base, local y externa, y restauración
│   └── supabase/         # Contraseña del rol de PostgREST e imagen de la base para Railway
├── scripts/
│   ├── capturar_en_nube.sh  # Lo ejecuta GitHub Actions (captura.yml)
│   └── generar_trazados.py  # Líneas del mapa, a mano cuando cambian
├── src/
│   ├── config.py         # Direcciones y ajustes compartidos
│   ├── env.py            # Generación de .env con claves aleatorias
│   ├── descargas.py      # descargar(): toda petición HTTP de la ingesta
│   ├── models.py         # Modelos Pydantic de lo que llega de Renfe
│   ├── processors/       # Lectura del GTFS, de los feeds en vivo y de los trazados
│   ├── pipeline/         # Capturas, programador (contenedor ingest) y recuperación de huecos
│   ├── servidor_mcp/     # Consulta de los datos desde agentes, en /mcp
│   └── storage/          # Escritura en la base, migraciones e histórico publicado
├── tests/                # pytest, con las mismas carpetas que src/ más despliegue/
├── docs/
│   ├── despliegue.md     # Guía para publicarlo en un servidor
│   ├── railway.md        # Cómo está publicado en Railway
│   ├── mcp.md            # Cómo conectar un agente
│   ├── steering/         # Normas y guías técnicas
│   ├── investigacion/    # Informes (p. ej. filtrado GTFS-RT)
│   └── historico/        # Fases y planes ya cerrados: no describen el estado actual
└── data/                 # Datos locales (gitignored)
```

## Reglas Clave

- **Todo en español**: código, docstrings, comentarios, commits y docs.
- **Steering obligatorio** en todo código nuevo (ver abajo).
- **Tipado estricto** en `src/` (basedpyright). `tests/` y `scripts/` son más laxos.
- **Nunca commitear secretos**: `.env` está ignorado; `.env.example` solo lleva
  marcadores `cambiar` que `make gen-env` rellena.
- **Esquema solo con migraciones** en `supabase/migrations/`. No editar la base
  a mano para cambios que deban persistir. Una tabla nueva hay que añadirla a la copia diaria
  (`src/storage/historico.py`); ver ADR-022.
- **Seguridad de la base**: RLS activo; lectura pública con `anon` para todas
  las tablas; sin políticas de escritura. La ingesta escribe directamente en PostgreSQL (ADR-023). Sus
  funciones (`cargar_dia`, `actualizar_delays`, `reiniciar_delays_ausentes`, `actualizar_posiciones`,
  `agrupar_numeros` y `calcular_retrasos`) están cerradas a `anon`.
- **Lo público pasa por nginx**: el puerto 80 de `front` es lo único que se abre a internet (a
  través de Caddy o del proxy de Railway) y solo deja leer. No publicar otros puertos fuera de `127.0.0.1` ni añadir
  escrituras a la API pública; ver ADR-018. Las consultas nuevas del frontend a funciones van con
  `{ get: true }`.
- **Railway**: no lee `compose.yaml`. Un cambio en `db`, `rest`, `front`, `ingest` o `mcp` (versión,
  variables, orden) va también en `.railway/railway.ts`; ver ADR-021.
- **Servidor MCP**: no lleva claves y solo lee la API pública, reenviando la IP del visitante para que
  nginx le aplique sus límites. Lo que no se sabe es `null`, nunca 0; ver ADR-019.
- **Gráficos del MCP**: `src/servidor_mcp/grafico.html` sirve dentro del chat y en `/grafico`. Tiene la
  apariencia de la web (un test compara los colores), no lleva dependencias y no se le insertan datos
  en el servidor; ver ADR-020.
- **Trenes sin datos**: Renfe no informa de un tercio de los viajes del GTFS. Un retraso 0 solo
  significa puntual si `circulaciones.con_datos` es verdadero; ver ADR-016.
- **Un tren, varios números**: el mismo tren se vende con varios. Para contarlo una vez hay que
  filtrar `circulaciones.principal is null`; ver ADR-017.
- **Identidad de un tren**: `(codigo_tren, fecha)`. La fecha que lleva el `trip_id`
  **no es** la del servicio, sino el inicio de su calendario, y cambia con cada GTFS
  publicado. El día de servicio lo decide la base (`servicio_en_curso`); ver ADR-011.
- **Frontend**: sin chat con IA, sin importación CSV y sin informes en PDF; los gráficos para llevar
  los da el servidor MCP (ADR-020).
  El mapa va en la página principal y debe mantener la atribución a OpenStreetMap. La configuración se lee de `window.__ENV__` (devuelto por `/env.js` en el
  contenedor) o de Vite en desarrollo.

## Steering Files

Estas son las normas y guías técnicas que definen cómo trabajar en Open Tren.
**Deben seguirse obligatoriamente** en todo nuevo código.

- [`docs/steering/convenciones-estilo.md`](docs/steering/convenciones-estilo.md) - Convenciones de código
- [`docs/steering/arquitectura.md`](docs/steering/arquitectura.md) - Arquitectura y patrones
- [`docs/steering/decisiones.md`](docs/steering/decisiones.md) - Decisiones técnicas (ADRs)
- [`docs/steering/testing.md`](docs/steering/testing.md) - Guía de testing

**Importante:** Estos archivos son **documentación viva**. Si necesitas cambiar
una convención, actualiza primero el steering file correspondiente.

## Recursos

- **Pendiente:** [`TODO.md`](TODO.md)
- **Histórico:** [`docs/historico/`](docs/historico/) guarda la consolidación, las primeras fases y el
  plan original. Para las reglas actuales, `docs/steering/`.

## Licencia

MIT (código) / CC-BY-4.0 (datos Renfe)
