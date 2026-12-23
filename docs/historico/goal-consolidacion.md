# Goal: consolidar Open Tren en un solo repo, desplegable en contenedores

**Rama:** `feat/consolidacion` · **Inicio:** 2026-12-21 · **Fin:** 2026-12-23

## Objetivo

Un único repositorio (`open-tren`) con el proyecto completo: ingesta en Python,
el dashboard de React hecho con Lovable y el esquema de Supabase. Todo se
despliega con un solo `docker compose up`, que levanta front, back (ingesta) y
Supabase auto-alojado.

## Origen

El proyecto estaba repartido en tres sitios:

- `open-tren` (rama `feat/db-storage`): Python con la migración a Supabase sin commitear.
- `opentren` (repo de Lovable): el dashboard de React y el esquema de Supabase.
- `open-tren-fase2` (worktree): una rama con un dashboard en Streamlit.

## Decisiones

| Tema           | Decisión                                                                  |
| -------------- | ------------------------------------------------------------------------- |
| Repo único     | `open-tren`. El front de Lovable vive en `frontend/`, con su historial.    |
| Contenedores   | Todo en un compose: front, ingesta y Supabase auto-alojado.               |
| Base de datos  | La del compose. El proyecto «staging» de Supabase ya no existe.           |
| Chat con IA    | Se quita, junto con el resumen IA del PDF.                                |
| Importación CSV| Se quita: la sustituye la ingesta y era un acceso de escritura abierto.    |
| Streamlit      | Se archiva al final, con visto bueno del dueño.                           |

## Definición de terminado

- [x] `git clone` + `docker compose up` levanta front, ingesta y Supabase sin pasos manuales salvo generar `.env`.
- [x] Las migraciones se aplican solas al arrancar la base.
- [x] El front carga con datos y el PDF se genera sin el resumen IA.
- [x] La ingesta captura tiempo real, avisos y GTFS estático, y escribe en la base.
- [x] Python: `make test` y `make lint` pasan.
- [x] Front: `tsc`, `eslint` y `vitest` pasan.
- [x] No quedan claves en el repo ni políticas de escritura abiertas.
- [x] `AGENTS.md`, steering docs y `README.md` describen el estado real.
- [x] PR abierto a `main` con todo lo anterior.

Fuera de alcance: backfill de datos históricos, despliegue en un servidor
concreto, publicación de imágenes en un registro.

## Plan

1. [x] Instantánea del trabajo pendiente y rama nueva.
2. [x] Traer el front de Lovable con su historial (`git subtree`).
3. [x] Limpiar el front: sin chat IA, sin importación, config en tiempo de ejecución.
4. [x] Esquema de Supabase limpio (una migración base) y cliente Python corregido.
5. [x] Compose: front, ingesta programada y Supabase auto-alojado.
6. [x] Tests, lint y type-check en verde.
7. [x] CI y docs.
8. [x] PR y cierre.

## Registro

- 2026-12-21 — Instantánea (`48e402c`), importación del front (`be1f9f7`).
  Los commits van sin firma: la clave GPG del dueño no puede firmar sin passphrase.
- 2026-12-21 — Front limpio y esquema base (`3f04d23`); pipeline reutilizable,
  programador y cliente Supabase (`ead1748`); compose con Supabase auto-alojado
  y tests (`202cbb7`). Después: docs, CI, Makefile y fixes de entorno.
- Verificado con Podman rootless: `docker compose up -d` levanta los 13
  servicios; `migrate` aplica la migración y termina; `ingest` carga 666 rutas,
  1330 viajes y actualiza retrasos (58 modificados en una pasada); front en
  :8080 carga 1330 trenes, RLS bloquea escrituras con `anon` y el PDF se genera
  desde el navegador sin errores de consola. Python: 158 tests, ruff y
  basedpyright (0 errores). Front: tsc, eslint (0 errores), vitest y build OK.
- Rama `feat/consolidacion` pusheada y PR abierto a `main`. Decisión del dueño:
  `opentren` y el worktree Streamlit quedan como legacy; todo va en este repo.
- Correcciones de la revisión independiente del PR: retrasos de viajes ausentes,
  filtros de fecha, viajes futuros en las métricas, orden de arranque, trayectos
  nocturnos, privilegios de `anon`, paginación y dependencias. Ver ADR-009.
- Correcciones de la segunda revisión: cancelaciones, feeds incompletos, recarga con
  la página abierta y restos de edge functions. Ver ADR-010.
- 2026-12-23 — Cierre. Después del PR #5 cambiaron cosas de esta lista: el PDF se quitó (ADR-020), de
  Supabase quedan PostgreSQL y PostgREST (ADR-018) y el histórico de febrero y marzo está cargado.
  `main` tiene el front en un solo commit; sus commits de Lovable se ven en el PR #5.
