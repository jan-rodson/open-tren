# Steering: Arquitectura

Documentación de la arquitectura del sistema.

## Flujo de Datos

```
┌──────────────┐   ┌───────────┐   ┌────────────┐   ┌──────────┐   ┌──────────────┐
│ APIs Renfe   │──▶│ Fetchers  │──▶│ Processors │──▶│ Pipeline │──▶│  PostgreSQL  │
│ GTFS-RT,     │   │ (async)   │   │ y modelos  │   │ + storage│   │              │
│ avisos, GTFS │   └───────────┘   └────────────┘   └──────────┘   │              │
└──────────────┘                                                    └──────┬───────┘
                                                                           │ PostgREST + RLS
                                                                           ▼
                                        ┌───────────┐   HTTPS     ┌──────────────┐
                                        │ Navegador │◀── Caddy ───│ nginx: React │
                                        │           │             │ y API pública│
                                        └───────────┘             └──────────────┘
```

La ingesta corre en el contenedor `ingest`, programada por
`src/pipeline/scheduler.py`. El frontend solo lee de la API REST (PostgREST)
con la clave `anon`; nunca escribe.

## Componentes

### 1. Configuración y entorno (`src/config.py`, `src/env.py`)

- `src/config.py`: URLs de Renfe, rutas de datos y `load_env()`, que carga `.env`
  (y `.env.local` si existe) sin pisar variables ya definidas en el entorno.
- `src/env.py`: genera `.env` a partir de `.env.example`, rellenando los
  marcadores `cambiar` con contraseñas aleatorias y JWT HS256 firmados con
  `JWT_SECRET` para `ANON_KEY` y `SERVICE_ROLE_KEY`.
- Se ejecuta con `make gen-env` (`python3 -m src.env`), sin instalar dependencias.

### 2. Fetchers (`src/fetchers/`)

Clientes HTTP async basados en `httpx` con reintentos (`tenacity`), timeout y
`User-Agent` obligatorio.

- `GtfsRtFetcher(BaseFetcher[dict[str, Any]])` → JSON parseado (retrasos o posiciones)
- `AvisosFetcher(BaseFetcher[list[Any]])` → lista de avisos
- `GtfsStaticFetcher(BaseFetcher[bytes])` → ZIP
- `CapturasNubeFetcher(BaseFetcher[dict[str, Any]])` → archivos de la rama `capturas`
- `HistoricoFetcher(BaseFetcher[list[Any]])` → releases con los días publicados y tablas de la API pública

Tipos: `FetcherResult[T]` genérico con `data`, `timestamp`, `url` y
`status_code`.

### 3. Modelos y processors (`src/models/`, `src/processors/`)

- `models/circulacion.py`: `Viaje`, `Ruta`, `Parada`, `Horario`, `Actualizacion` y
  `Posicion` (Pydantic).
- `processors/trip_id.py`: extrae el código de tren del `trip_id` de Renfe (formato
  `<código><YYYY-MM-DD>`). Esa fecha es el inicio del calendario, no el día de
  servicio (ver ADR-011).
- `processors/gtfs_rt.py`: `GtfsRtLoader.parsear_feed()` convierte el feed en
  `Actualizacion(trip_id, delay_segundos, schedule_relationship, proxima_parada)`.
- `processors/posiciones.py`: convierte el feed VehiclePositions en `Posicion`.
- `processors/gtfs_static.py`: carga rutas, paradas y los viajes de un día según
  `calendar.txt` y `calendar_dates.txt`, con la hora de cada parada.
- `processors/trazados.py`: camino más corto por la red de vías de OpenStreetMap
  entre dos paradas (ver ADR-014). Solo lo usa `scripts/generar_trazados.py`.

### 4. Pipeline (`src/pipeline/`)

- `tiempo_real.py`: descarga, guarda un snapshot JSON cada cierto tiempo y llama a
  `storage.update_delays()`.
- `posiciones.py`: descarga las posiciones y llama a
  `storage.actualizar_posiciones()`.
- `avisos.py`: descarga y guarda snapshot JSON de avisos.
- `gtfs_estatico.py`: descarga el ZIP, extrae el GTFS y carga rutas, paradas,
  circulaciones y horarios de hoy y los próximos N días.
- `recuperacion.py`: importa capturas antiguas, del disco o de la rama `capturas`, y elige
  el GTFS que estaba publicado cada día (ver ADR-015).
- `scheduler.py`: `TareaPeriodica`, `TareaDiaria` y `Programador` (asyncio).
  Configuración por entorno: `INTERVALO_TIEMPO_REAL_SEGUNDOS`,
  `INTERVALO_POSICIONES_SEGUNDOS`, `INTERVALO_SNAPSHOT_MINUTOS`,
  `INTERVALO_AVISOS_MINUTOS`, `GTFS_HORA`, `GTFS_DIAS_FUTUROS`,
  `EJECUTAR_AL_ARRANCAR` y `CAPTURAS_REPO`. Tras cada captura de retrasos correcta llama a
  `PING_INGESTA_URL`, para que un servicio externo avise si deja de hacerlo.

### 5. Storage (`src/storage/`)

- `save_snapshot()`: escribe snapshots crudos bajo `data/raw/` o `/app/data`.
- `supabase_client.py`:
  - `Almacenamiento` (interfaz), `SupabaseStorage` (cliente real) y
    `DryRunStorage` (tests y simulación; registra operaciones sin escribir).
  - `update_delays()` llama a la RPC `actualizar_delays` con todo el feed.
  - `reiniciar_ausentes()` llama a la RPC `reiniciar_delays_ausentes` con todos los
    viajes del feed (ver ADR-009 y ADR-010).
  - `actualizar_posiciones()` y `calcular_retrasos()` llaman a la RPC del mismo nombre.
  - `upsert_rutas()` / `upsert_paradas()` hacen upsert por lotes y
    `cargar_circulaciones()` llama a la RPC `cargar_dia` una vez por día.
- `migrations.py`: aplica `supabase/migrations/*.sql` en orden, registra las
  versiones en `supabase_migrations.schema_migrations` y es idempotente. Se
  ejecuta con `python -m src.storage.migrations`.
- `ejemplo.py`: carga en una base nueva la semana real que hay en `supabase/ejemplo/`, con las fechas
  movidas semanas enteras para que acabe en los últimos días (`make ejemplo`). Se niega si la base ya
  tiene días anteriores a hoy, para no mezclar fechas falsas con un histórico de verdad.
- `historico.py`: guarda en archivos los días que no están en las releases de GitHub, leídos de la API
  pública (lo ejecuta `.github/workflows/copia.yml`), y carga en la base los publicados que le falten
  (`make historico`). Ver ADR-022.

### 6. Scripts (`scripts/`)

- `ingestar.py`: programador de capturas (comando del contenedor `ingest`).
- `procesar_tiempo_real.py`, `capturar_avisos.py`, `procesar_gtfs_static.py`:
  ejecución manual de cada captura. Escriben donde digan `SUPABASE_URL` y `SUPABASE_KEY`, que en el
  `.env` generado son la API del propio equipo.
- `importar_capturas.py`: carga en la base un histórico de capturas guardado en disco.
- `capturar_en_nube.sh`: guarda una captura en la rama `capturas`. Lo ejecuta
  `.github/workflows/captura.yml`; no usa la base ni secretos.
- `gen_env.py`: genera `.env`.
- `generar_trazados.py`: crea `frontend/public/trazados.json`. Se ejecuta a mano
  cuando aparecen paradas o líneas nuevas; el resultado se versiona.

### 7. Base de datos (`supabase/migrations/`)

Tablas en `public`:

- `rutas(route_id PK, tipo_servicio, origen_nombre, destino_nombre)`
- `paradas(parada_id PK, nombre, latitud, longitud)`
- `circulaciones((codigo_tren, fecha) PK, trip_id, route_id FK, hora_salida,
  hora_llegada, delay_segundos, proxima_parada, cancelado, ausente_desde, con_datos,
  principal, updated_at)`
- `horarios((codigo_tren, fecha, orden) PK, parada_id FK, llegada, salida, delay_segundos)`:
  el retraso es el que tenía el tren al llegar a la parada, o null si no se sabe.
- `observaciones((codigo_tren, fecha, capturado_en) PK, parada_id, delay_segundos)`:
  una fila por cada cambio de retraso o de próxima parada (ver ADR-012).
- `posiciones(vehiculo_id PK, codigo_tren, fecha, latitud, longitud, estado,
  parada_id, capturado_en)`: solo la última de cada vehículo (ver ADR-013).

`circulaciones.con_datos` dice si Renfe ha informado del tren alguna vez. Lo pone un
trigger al insertar en `observaciones`.

`circulaciones.principal` es null en los trenes y, en los demás números con los que se vende
un mismo tren, el código de este (ver ADR-017). Para no contar un tren varias veces, toda
consulta sobre `circulaciones` tiene que filtrar `principal is null`.

Funciones que usa la ingesta, reservadas a `service_role`:

- `cargar_dia(date, jsonb, jsonb)`: circulaciones y horarios de un día. Al terminar llama a
  `agrupar_numeros(date)`, que rellena `principal`.
- `actualizar_delays(jsonb, timestamptz)`: retrasos, cancelaciones e histórico. Solo
  toca filas existentes y que cambian (`is distinct from`).
- `reiniciar_delays_ausentes(text[], timestamptz)`: ver ADR-009 y ADR-010.

  Ambas admiten capturas desordenadas: una antigua completa `observaciones` sin tocar el
  estado de un tren del que ya se sabe algo posterior (ver ADR-015).
- `actualizar_posiciones(jsonb, timestamptz)`: sustituye las posiciones.
- `calcular_retrasos(date)`: rellena `horarios.delay_segundos` a partir de `observaciones`. El
  programador la llama cada 5 minutos para hoy y ayer.

Funciones de solo lectura, abiertas a `anon`:

- `buscar_trenes(desde, hasta, origen, destino, tipo, numero)`: los trenes y los tramos que
  enseña el dashboard, en un solo JSON (ver ADR-017).
- `destinos_desde(origen, desde, hasta)`: paradas a las que se llega sin transbordo.
- `cobertura(desde, hasta)`: trenes que ya han debido salir cada día y de cuántos hay datos. La usa el
  servidor MCP para distinguir un día sin ingesta de un día sin trenes.

`servicio_en_curso` y `servicio_cancelado` deciden a qué día corresponde un tren.

Reglas:

- **RLS activo** en todas las tablas. Única política: `SELECT` para `anon` y
  `authenticated`. No hay políticas de escritura.
- Índices por `fecha`, `route_id`, `(fecha, principal)`, `horarios(parada_id, fecha)` y
  parcial de retrasos > 120 s.
- Trigger `set_updated_at` en `circulaciones`.

### 8. Frontend (`frontend/`)

- React + Vite + TypeScript; en producción nginx sirve el build.
- Configuración en tiempo de ejecución: `frontend/docker-entrypoint.d/40-envjs.sh`
  escribe `/env.js` con `window.__ENV__` a partir de las variables del
  contenedor. `src/integrations/supabase/client.ts` lee primero `window.__ENV__`
  y, en desarrollo, cae a `import.meta.env.VITE_*`.
- Una sola página, el dashboard (`/`): filtros, indicadores, mapa con la lista de trenes
  (`SeccionMapa`, carga diferida) y gráficos. Todo sigue los mismos filtros. El mapa usa
  Leaflet con teselas de OpenStreetMap; el tren elegido va en la URL (`?tren=…&fecha=…`) y
  se quita al filtrar. Las consultas están en `src/hooks/` y la lógica, en `src/lib/`.
- Los filtros de origen y destino son dos paradas cualesquiera del recorrido y se buscan
  escribiendo parte del nombre; el de número admite cualquiera de los que tiene el tren.
- Sin chat IA, sin importación CSV y sin informes en PDF (ADR-020).
- La API está en la misma dirección que la web (`window.location.origin`). Las funciones se piden
  por GET (`{ get: true }`) para que nginx pueda guardar la respuesta en caché.
- nginx hace fallback a `index.html` para las rutas SPA, marca `env.js` como
  `no-store` y pone las cabeceras de seguridad. Un recurso externo nuevo (teselas, fuentes) hay que
  permitirlo en la `Content-Security-Policy` de `frontend/nginx.conf`.

### 9. Servidor MCP (`src/servidor_mcp/`)

Consulta de los datos desde agentes, en `/mcp` (ver ADR-019 y [`mcp.md`](../mcp.md)).

- `api.py`: `ApiPublica` lee de la API pública, como el dashboard, y guarda en memoria 10 minutos las
  estaciones y las rutas. Reenvía la IP del visitante en `X-Real-IP`.
- `servidor.py`: las siete herramientas, sus respuestas (modelos Pydantic) y el arranque por HTTP, sin
  sesiones. Los errores que puede corregir el agente se lanzan como `ToolError`, con la solución.
- `grafico.html`: la página que dibuja lo que devuelven `grafico_puntualidad` y `grafico_tren`
  (ADR-020). Dentro de un chat recibe los datos del cliente (MCP Apps); abierta en `/grafico`, los pide
  a `/mcp` con los argumentos de su dirección. Su política de seguridad permite el script por su
  huella, que se calcula al arrancar. Repite los colores de `index.css` y `service-colors.ts`, y un test
  avisa si dejan de coincidir.
- Los criterios de estado y de retraso son los de `frontend/src/lib/train-utils.ts` y `KpiCards.tsx`:
  si cambian en un sitio, hay que cambiarlos en el otro.

### 10. Despliegue (`compose.yaml`, `deploy/`)

| Servicio | Qué hace | Puerto publicado |
| --- | --- | --- |
| `caddy` | HTTPS con certificado automático. Solo con el perfil `produccion` | 80 y 443 |
| `front` | nginx con la web y la API pública (80) y la API interna (8000) | 8080 y 8000, en `127.0.0.1` |
| `ingest` | Programador de capturas | — |
| `mcp` | Servidor MCP. nginx lo publica en `/mcp` y `/grafico` | — |
| `migrate` | Aplica las migraciones una vez y termina | — |
| `rest` | PostgREST | — |
| `db` | PostgreSQL de Supabase, que trae los roles `anon` y `service_role` | — |
| `copias` | `pg_dump` diario a `./copias` y, opcionalmente, a un destino externo | — |

Los dos puertos de `front` separan a quien visita de quien escribe (ADR-018):

- **80, público:** solo GET y HEAD, siempre como `anon` (nginx quita `Authorization`), con límite
  por visitante (10 peticiones/s; 1/s en `buscar_trenes`) y caché de 10 s (60 s la búsqueda).
- **8000, interno:** la API completa. La usan la ingesta y las herramientas del propio equipo.

Los datos están en volúmenes con nombre: `docker compose down` los conserva y `down -v` los borra.
La puesta en marcha en un servidor está en [`despliegue.md`](../despliegue.md).

En Railway corren `db`, `rest`, `front`, `ingest` y `mcp`, descritos en `.railway/railway.ts` (ADR-021 y
[`railway.md`](../railway.md)). Es la misma aplicación con otros nombres de red: `REST_HOST` y `MCP_HOST`
le dicen a nginx dónde están los demás.

## Endpoints de Datos

| Fuente        | URL                                                                                                                                                              | Formato |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| GTFS-RT       | `https://gtfsrt.renfe.com/trip_updates_LD.json`                                                                                                                  | JSON    |
| Posiciones    | `https://gtfsrt.renfe.com/vehicle_positions_LD.json`                                                                                                             | JSON    |
| Avisos        | `https://www.renfe.com/content/renfe/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/jcr:content/root/responsivegrid/rfincidentreports_co.noticeresults.json` | JSON    |
| GTFS Estático | `https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip`                                                                                                | ZIP     |

**Nota**: el GTFS-RT no contiene todos los trenes, sobre todo faltan puntuales. Desde
algún momento posterior a marzo de 2026 indica también la próxima parada de cada uno.
