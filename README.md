# Open Tren 🚄

Dashboard de puntualidad ferroviaria en España. Captura datos de Renfe
(GTFS-RT, avisos y GTFS estático), los guarda en PostgreSQL y los muestra en un
dashboard interactivo.

Todo el proyecto —dashboard, ingesta y Supabase— se despliega con un solo
`docker compose up`.

## Qué incluye

- **`frontend/`**: dashboard React + Vite + Tailwind servido por nginx.
- **`src/` + `scripts/`**: ingesta en Python que descarga Renfe cada
  minuto, asigna cada tren a su día de servicio y escribe en la base.
- **`supabase/` + `deploy/`**: esquema versionado y configuración de Supabase
  auto-alojado (PostgreSQL, Kong, Auth, REST, Realtime, Storage, Studio...).
- **`compose.yaml`**: front, ingesta programada, migraciones automáticas y
  Supabase, todo en un stack.

## Arranque rápido

Requisitos: Docker (con Compose v2) o Podman con el CLI de Docker, y Python 3.12+
para generar el `.env`.

```bash
# 1. Generar .env con contraseñas, JWT_SECRET y claves anónima/servicio
#    (no pisa un .env existente; usa --force para regenerarlo)
uv run python scripts/gen_env.py

# 2. Levantar todo: base de datos, migraciones, Supabase, ingesta y front
docker compose up -d

# 3. Abrir el dashboard
#    http://localhost:8080
```

La primera vez `migrate` aplica el esquema y termina; `ingest` arranca y hace
una captura inicial (si `EJECUTAR_AL_ARRANCAR=true`, por defecto) antes de
seguir con su calendario: posiciones cada 30 s, retrasos cada minuto, avisos cada
60 min y GTFS estático a las 03:20 (hora de Madrid).

- **Front:** <http://localhost:8080> (configurable con `FRONTEND_PORT`).
- **API de Supabase (Kong):** <http://localhost:8000> (configurable con
  `KONG_HTTP_PORT`).
- **Studio:** <http://localhost:8000> con usuario/contraseña
  (`DASHBOARD_USERNAME` / `DASHBOARD_PASSWORD` de `.env`).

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
Renfe (GTFS-RT, avisos, GTFS) ──▶ fetchers ──▶ processors ──▶ Supabase/PostgreSQL
                                                              (Kong + PostgREST)
                                                                     │
Dashboard React (nginx) ◀── REST con ANON_KEY (solo lectura) ◀───────┘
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
- **Frontend:** lee de la API REST con la clave pública. En el contenedor la
  configuración se inyecta al arrancar en `/env.js`
  (`window.__ENV__`), así que la misma imagen sirve para cualquier dominio.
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
- **PDF:** el informe se genera en el navegador con los datos ya cargados, sin
  servicios externos ni resumen con IA.

## Variables de entorno

`.env.example` documenta todas las variables del despliegue. Las más relevantes:

| Variable | Descripción |
| --- | --- |
| `FRONTEND_PORT` | Puerto publicado del dashboard (8080). |
| `KONG_HTTP_PORT` | Puerto público de la API de Supabase (8000). |
| `SUPABASE_PUBLIC_URL` | URL pública de la API (cámbiala con dominio/HTTPS). |
| `SITE_URL` | URL pública del dashboard. |
| `POSTGRES_PASSWORD`, `JWT_SECRET`, `ANON_KEY`, `SERVICE_ROLE_KEY` | Generadas por `scripts/gen_env.py`. |
| `EJECUTAR_AL_ARRANCAR` | Si la ingesta hace una captura completa al arrancar (`true`). |
| `INTERVALO_TIEMPO_REAL_SEGUNDOS` | Frecuencia de captura de retrasos (60). |
| `INTERVALO_POSICIONES_SEGUNDOS` | Frecuencia de captura de posiciones (30). |
| `INTERVALO_SNAPSHOT_MINUTOS` | Cada cuánto se guarda en disco una copia del GTFS-RT (15). |
| `INTERVALO_AVISOS_MINUTOS` | Frecuencia de captura de avisos (60). |
| `GTFS_HORA`, `GTFS_DIAS_FUTUROS` | Hora local de Madrid de la carga GTFS (03:20) y días a cargar (7). |
| `CAPTURAS_REPO` | Repositorio con la rama `capturas` para rellenar huecos; vacío, no se usa. |

Para publicar en un servidor con dominio, cambia los puertos, las URLs
(`SUPABASE_PUBLIC_URL`, `API_EXTERNAL_URL`, `SITE_URL`) y pon delante un proxy
con TLS.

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

- [Objetivo de la consolidación](./docs/goal-consolidacion.md)
- [Arquitectura](./docs/steering/arquitectura.md)
- [Decisiones técnicas](./docs/steering/decisiones.md)
- [Convenciones de estilo](./docs/steering/convenciones-estilo.md)
- [Testing](./docs/steering/testing.md)
- [Fase 0: Exploración](./docs/fase-0-exploracion.md)
- [Fase 1: Pipeline de Ingesta](./docs/fase-1-1-pipeline-ingestion.md)

## Licencia

- Código: [MIT](./LICENSE)
- Datos: CC-BY-4.0 (Renfe)
- Trazados y mapa base: © colaboradores de OpenStreetMap
  ([ODbL](https://www.openstreetmap.org/copyright))

---

*Proyecto independiente sin afiliación oficial con Renfe.*
