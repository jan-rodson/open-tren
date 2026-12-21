# Goal: consolidar Open Tren en un solo repo, desplegable en contenedores

**Rama:** `feat/consolidacion` · **Inicio:** 2026-12-21 · **Estado:** en curso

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

- [ ] `git clone` + `docker compose up` levanta front, ingesta y Supabase sin pasos manuales salvo generar `.env`.
- [ ] Las migraciones se aplican solas al arrancar la base.
- [ ] El front carga con datos y el PDF se genera sin el resumen IA.
- [ ] La ingesta captura tiempo real, avisos y GTFS estático, y escribe en la base.
- [ ] Python: `make test` y `make lint` pasan.
- [ ] Front: `tsc`, `eslint` y `vitest` pasan.
- [ ] No quedan claves en el repo ni políticas de escritura abiertas.
- [ ] `AGENTS.md`, steering docs y `README.md` describen el estado real.
- [ ] PR abierto a `main` con todo lo anterior.

Fuera de alcance: backfill de datos históricos, despliegue en un servidor
concreto, publicación de imágenes en un registro.

## Plan

1. [x] Instantánea del trabajo pendiente y rama nueva.
2. [x] Traer el front de Lovable con su historial (`git subtree`).
3. [ ] Limpiar el front: sin chat IA, sin importación, config en tiempo de ejecución.
4. [ ] Esquema de Supabase limpio (una migración base) y cliente Python corregido.
5. [ ] Compose: front, ingesta programada y Supabase auto-alojado.
6. [ ] Tests, lint y type-check en verde.
7. [ ] CI y docs.
8. [ ] PR y cierre.

## Registro

- 2026-12-21 — Instantánea (`48e402c`), importación del front (`be1f9f7`).
  Los commits van sin firma: la clave GPG del dueño no puede firmar sin passphrase.
