# Steering: Arquitectura

Documentación de la arquitectura del sistema.

## Flujo de Datos

```
┌──────────────┐   ┌───────────┐   ┌────────────┐   ┌──────────┐   ┌──────────────┐
│ APIs Renfe   │──▶│ Fetchers  │──▶│ Processors │──▶│ Pipeline │──▶│  Supabase    │
│ GTFS-RT,     │   │ (async)   │   │ y modelos  │   │ + storage│   │  PostgreSQL  │
│ avisos, GTFS │   └───────────┘   └────────────┘   └──────────┘   │  (compose)   │
└──────────────┘                                                    └──────┬───────┘
                                                                           │ REST + RLS
                                                                           ▼
                                                                  ┌──────────────┐
                                                                  │  Frontend    │
                                                                  │ React + nginx│
                                                                  └──────────────┘
```

La ingesta corre en el contenedor `ingest`, programada por
`src/pipeline/scheduler.py`. El frontend solo lee de la API REST de Supabase
con la clave `anon`; nunca escribe.

## Componentes

### 1. Configuración y entorno (`src/config.py`, `src/env.py`)

- `src/config.py`: URLs de Renfe, rutas de datos y `load_env()`, que carga `.env`
  (y `.env.local` si existe) sin pisar variables ya definidas en el entorno.
- `src/env.py`: genera `.env` a partir de `.env.example`, rellenando los
  marcadores `cambiar` con contraseñas aleatorias y JWT HS256 firmados con
  `JWT_SECRET` para `ANON_KEY` y `SERVICE_ROLE_KEY`.
- `scripts/gen_env.py` es el entry point CLI.

### 2. Fetchers (`src/fetchers/`)

Clientes HTTP async basados en `httpx` con reintentos (`tenacity`), timeout y
`User-Agent` obligatorio.

- `GtfsRtFetcher(BaseFetcher[dict[str, Any]])` → JSON parseado
- `AvisosFetcher(BaseFetcher[list[Any]])` → lista de avisos
- `GtfsStaticFetcher(BaseFetcher[bytes])` → ZIP

Tipos: `FetcherResult[T]` genérico con `data`, `timestamp`, `url` y
`status_code`.

### 3. Modelos y processors (`src/models/`, `src/processors/`)

- `models/circulacion.py`: `Viaje` y `Ruta` (Pydantic).
- `processors/trip_id.py`: extrae código de tren y fecha del `trip_id` de Renfe
  (formato `<código><YYYY-MM-DD>`).
- `processors/gtfs_rt.py`: `GtfsRtLoader.parsear_feed()` convierte el feed en
  `Actualizacion(trip_id, delay_segundos, schedule_relationship)` y
  `filtrar_vigentes()` descarta servicios ya finalizados (ver ADR-008).
- `processors/gtfs_static.py`: carga `routes.txt` y `trips.txt` del GTFS.

### 4. Pipeline (`src/pipeline/`)

- `tiempo_real.py`: descarga, guarda snapshot JSON, filtra vigentes y llama a
  `storage.update_delays()`.
- `avisos.py`: descarga y guarda snapshot JSON de avisos.
- `gtfs_estatico.py`: descarga el ZIP, extrae el GTFS y hace upsert de rutas y
  circulaciones de los próximos N días.
- `scheduler.py`: `TareaPeriodica`, `TareaDiaria` y `Programador` (asyncio).
  Configuración por entorno: `INTERVALO_TIEMPO_REAL_MINUTOS`,
  `INTERVALO_AVISOS_MINUTOS`, `GTFS_HORA`, `GTFS_DIAS_FUTUROS`,
  `EJECUTAR_AL_ARRANCAR`.

### 5. Storage (`src/storage/`)

- `save_snapshot()`: escribe snapshots crudos bajo `data/raw/` o `/app/data`.
- `supabase_client.py`:
  - `Almacenamiento` (interfaz), `SupabaseStorage` (cliente real) y
    `DryRunStorage` (tests y simulación; registra operaciones sin escribir).
  - `update_delays()` llama a la RPC `actualizar_delays` en lotes.
  - `reiniciar_ausentes()` llama a la RPC `reiniciar_delays_ausentes` con todos los
    viajes del feed (ver ADR-009 y ADR-010).
  - `upsert_rutas()` / `upsert_circulaciones()` hacen upsert por lotes.
  - `obtener_por_filtros()` lee circulaciones con filtros de fecha, tipo de
    servicio, origen y destino.
- `migrations.py`: aplica `supabase/migrations/*.sql` en orden, registra las
  versiones en `supabase_migrations.schema_migrations` y es idempotente. Se
  ejecuta con `python -m src.storage.migrations`.

### 6. Scripts (`scripts/`)

- `ingestar.py`: programador de capturas (comando del contenedor `ingest`).
- `procesar_tiempo_real.py`, `capturar_avisos.py`, `procesar_gtfs_static.py`:
  ejecución manual de cada captura.
- `gen_env.py`: genera `.env`.
- `analisis_patrones_trips.py`: utilidad de análisis.

### 7. Base de datos (`supabase/migrations/`)

Dos tablas en `public`:

- `rutas(route_id PK, tipo_servicio, origen_nombre, destino_nombre)`
- `circulaciones(trip_id PK, codigo_tren, fecha, route_id FK, hora_salida,
  hora_llegada, delay_segundos, cancelado, ausente_desde, updated_at)`

Reglas:

- **RLS activo** en ambas tablas. Única política: `SELECT` para `anon` y
  `authenticated`. No hay políticas de escritura.
- La escritura y la RPC `actualizar_delays(jsonb)` y
  `reiniciar_delays_ausentes(text[], timestamptz)` quedan reservadas a
  `service_role` (usado solo por la ingesta).
- `actualizar_delays` solo actualiza filas existentes y solo cuando el retraso
  cambia (`is distinct from`).
- Índices por `fecha`, `route_id` y parcial de retrasos > 120 s.
- Trigger `set_updated_at` en `circulaciones`.

### 8. Frontend (`frontend/`)

- React + Vite + TypeScript; en producción nginx sirve el build.
- Configuración en tiempo de ejecución: `frontend/docker-entrypoint.d/40-envjs.sh`
  escribe `/env.js` con `window.__ENV__` a partir de las variables del
  contenedor. `src/integrations/supabase/client.ts` lee primero `window.__ENV__`
  y, en desarrollo, cae a `import.meta.env.VITE_*`.
- Sin chat IA, sin importación CSV y sin resumen IA en el PDF; el PDF se genera
  localmente con los datos ya cargados.
- nginx hace fallback a `index.html` para las rutas SPA y marca `env.js` como
  `no-store`.

### 9. Despliegue (`compose.yaml`, `deploy/supabase/`)

Servicios:

- Aplicación: `migrate` (una vez y termina), `ingest` (programador),
  `front` (nginx con el build).
- Supabase auto-alojado: `db`, `kong`, `rest`, `auth`, `realtime`, `storage`,
  `imgproxy`, `meta`, `studio`, `supavisor`. Configuración en
  `deploy/supabase/volumes/` (sin edge functions).
- Volúmenes con nombre para la base y la ingesta; `docker compose down`
  conserva datos y `down -v` los borra.

## Endpoints de Datos

| Fuente        | URL                                                                                                                                                              | Formato |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| GTFS-RT       | `https://gtfsrt.renfe.com/trip_updates_LD.json`                                                                                                                  | JSON    |
| Avisos        | `https://www.renfe.com/content/renfe/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/jcr:content/root/responsivegrid/rfincidentreports_co.noticeresults.json` | JSON    |
| GTFS Estático | `https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip`                                                                                                | ZIP     |

**Nota**: GTFS-RT solo contiene trenes con retrasos, no los puntuales.
