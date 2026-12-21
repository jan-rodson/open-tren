# Estado del Proyecto - Open Tren

**Fecha:** 2026-12-21  
**Estado:** consolidación en un solo repo desplegable con contenedores ✅

---

## Resumen

Un único repositorio (`open-tren`) con todo el proyecto:

- **Ingesta Python** que captura tiempo real, avisos y GTFS estático de Renfe.
- **Dashboard React** (procedente del proyecto Lovable, con su historial).
- **Esquema Supabase** versionado en una migración base.
- **Un solo `docker compose up`** levanta frontend, ingesta programada,
  migraciones y Supabase auto-alojado.

---

## Estructura

```
open-tren/
├── compose.yaml          # Stack completo (app + Supabase auto-alojado)
├── Dockerfile            # Imagen Python (ingesta y migraciones)
├── .env.example          # Plantilla; scripts/gen_env.py crea .env
├── frontend/             # React + Vite + Tailwind, nginx en producción
├── supabase/
│   ├── config.toml
│   └── migrations/       # Migración base (tablas, RLS, función de delays)
├── deploy/supabase/      # Configuración de Supabase auto-alojado
├── src/
│   ├── config.py         # URLs y carga de entorno
│   ├── env.py            # Generación de .env y claves JWT
│   ├── fetchers/         # Clientes HTTP async (GTFS-RT, avisos, GTFS)
│   ├── models/           # Modelos Pydantic
│   ├── processors/       # Parseo/filtrado GTFS-RT, GTFS y trip_id
│   ├── pipeline/         # Capturas y programador periódico
│   └── storage/          # Snapshots, migraciones y cliente Supabase
├── scripts/              # Entry points ejecutables
├── tests/                # Tests pytest
└── docs/                 # Documentación y steering
```

---

## Arranque

```bash
uv run python scripts/gen_env.py   # crea .env con claves aleatorias
docker compose up -d               # base, migraciones, ingesta y front
# Dashboard: http://localhost:8080
```

La ingesta corre en el contenedor `ingest`: tiempo real cada 15 min, avisos
cada 60 min y GTFS estático a las 03:20 (hora de Madrid). Las migraciones se
aplican solas al arrancar (`migrate`).

---

## Comandos

```bash
make check          # pytest + ruff + basedpyright + vitest + tsc + eslint
make test           # pytest
make test-frontend  # vitest
make lint           # ruff check + ruff format --check + basedpyright
make lint-frontend  # tsc + eslint
make up             # docker compose up -d --build
make down           # parar contenedores (conserva datos)
make logs           # logs de la ingesta
make reset-db       # parar y borrar volúmenes (¡borra datos!)
```

---

## Flujo de datos

```
Renfe (GTFS-RT, avisos, GTFS) ──▶ fetchers ──▶ processors ──▶ PostgreSQL
                                                              (Supabase auto-alojado)
                                                                      │
Dashboard React ◀── REST con ANON_KEY (solo lectura, RLS) ◀──────────┘
```

- `filtrar_vigentes` descarta actualizaciones GTFS-RT de servicios finalizados.
- Un tren que falta del feed en dos capturas seguidas, la primera antes de su llegada
  programada, vuelve a retraso 0; si falta después, conserva el último conocido.
- Las métricas y el PDF solo cuentan trenes que ya han salido y no están cancelados.
- `service_role` es la única clave con escritura; `anon` solo lee.
- El frontend recibe su configuración en `/env.js` al arrancar.

---

## Stack

### Backend (Python 3.12+)

- `httpx` + `tenacity` para descargas con reintentos
- `pydantic` para modelos
- `gtfs-kit` para GTFS estático
- `supabase` (PostgREST) y `psycopg` para migraciones
- `pytest`, `respx`, `ruff`, `basedpyright` (estricto en `src/`)

### Frontend

- React 18 + TypeScript + Vite
- Tailwind CSS + shadcn/ui + Recharts
- vitest, eslint y tsc
- PDF generado en el navegador (sin resumen IA)

### Infraestructura

- Docker Compose / Podman: front (nginx), ingesta, migraciones
- Supabase auto-alojado: PostgreSQL, Kong, PostgREST, Auth, Realtime,
  Storage, imgproxy, meta, Studio y Supavisor

---

## Estado de implementación

| Componente | Estado | Notas |
| --- | --- | --- |
| Fetchers (APIs Renfe) | ✅ | GTFS-RT, avisos, GTFS estático |
| Pipeline y programador | ✅ | Tiempo real, avisos y GTFS; contenedor `ingest` |
| Esquema y RLS | ✅ | Migración base, solo lectura pública, escritura `service_role` |
| Migraciones automáticas | ✅ | Servicio `migrate` al arrancar |
| Frontend | ✅ | Dashboard, filtros, gráficos, PDF local; sin chat IA ni CSV |
| Compose completo | ✅ | Probado con Podman rootless |
| Tests Python | ✅ | 158 tests |
| Calidad | ✅ | ruff, basedpyright, tsc, eslint |
| CI | ✅ | Workflow de tests, lint y build |
| Backfill histórico | ⏳ | Fuera de alcance de la consolidación |

---

**Estado general:** ✅ Listo para desplegar con `docker compose up`.
