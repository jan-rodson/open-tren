# Steering: Testing

Guía para escribir tests en Open Tren.

## Framework

- **pytest**: Framework principal (Python)
- **pytest-asyncio**: Soporte para async/await
- **respx**: Mock de httpx
- **vitest**: Tests del frontend

## Estructura de Tests

```
tests/
├── conftest.py                 # Fixtures compartidos (GTFS de ejemplo, etc.)
├── test_env.py                 # Generación de .env y JWT
├── fetchers/                   # Fetchers (respx)
├── models/                     # Modelos Pydantic
├── processors/                 # trip_id, GTFS-RT, posiciones, GTFS y trazados
├── pipeline/                   # tiempo_real, avisos/GTFS y scheduler
├── servidor_mcp/               # herramientas MCP, con cliente en memoria
├── storage/                    # cliente Supabase, migraciones y snapshots
└── despliegue/                 # stack levantado: puertos, permisos, límites y copias
frontend/src/**/*.test.ts(x)    # Tests de vitest
```

## Comandos

```bash
make test                          # pytest -v
make test-frontend                 # vitest
make lint                          # ruff + format + basedpyright
make lint-frontend                 # tsc + eslint
make check                         # todo

uv run pytest tests/ -v
uv run pytest tests/ --cov=src
uv run pytest tests/pipeline/test_scheduler.py -q
uv run pytest tests/ --lf          # solo los que fallaron
cd frontend && npm test
```

## Patrones de Testing

### Fetcher con respx

```python
@pytest.mark.asyncio
async def test_fetch_success():
    """Given: una respuesta válida. When: se hace fetch. Then: devuelve los datos."""
    url = "https://gtfsrt.renfe.com/trip_updates_LD.json"

    with respx.mock:
        respx.get(url).mock(return_value=httpx.Response(200, json={"entity": []}))

        async with GtfsRtFetcher(url=url, user_agent="test") as fetcher:
            result = await fetcher.fetch()
            assert result.data == {"entity": []}
            assert result.status_code == 200
```

### Errores y reintentos

Los fetchers convierten errores HTTP, timeout y JSON inválido en `FetcherError`
y reintentan según `tenacity`. Tests de 404/timeout usan `respx` con
`side_effect`.

### Storage sin red ni base real

- `DryRunStorage` registra cada operación en `operaciones` para tests de
  pipeline y programador.
- Los tests de `SupabaseStorage` sustituyen `create_client` por un doble y
  verifican las llamadas (lotes, `on_conflict`, RPC).
- Los tests de migraciones sustituyen `psycopg.connect` por una conexión falsa
  que registra las sentencias ejecutadas.

### Pipeline y programador

- `tests/pipeline/test_scheduler.py` usa un reloj falso y un `dormir` inyectado
  para avanzar el tiempo sin esperas reales, y comprueba orden de tareas,
  recuperación ante fallos y parada.
- Los tests de capturas simulan la API con `respx` y usan `DryRunStorage` o
  `tmp_path` para los snapshots.

### Servidor MCP

- `tests/servidor_mcp/` conecta el `Client` del SDK directamente al servidor, sin red, y simula la API
  con `respx`. Se comprueba lo que lee el agente, también en los errores.

### Frontend

- Tests con vitest y Testing Library; evitar `any` para que eslint y tsc pasen.

## Reglas

### Nomenclatura

- `test_<funcionalidad>_<escenario>`
- Docstring en español con formato **Given / When / Then**:
  `"""Given: ... When: ... Then: ..."""`

### Organización

- 1 archivo de test por módulo (`tests/storage/test_supabase_client.py`).
- Grupos con `# region` / `# endregion`.
- Tests independientes: no depender del orden ni compartir estado.

### Cobertura

- **Código nuevo**: mínimo 80%.
- **Código modificado**: mínimo 60%.
- Ejecutar `uv run pytest tests/ --cov=src`.

### Casos obligatorios

- Validar inputs límite, vacíos y malformados.
- Errores de red (404, timeout, JSON inválido) y reintentos.
- No hacer peticiones reales en tests: todo el I/O (httpx, Supabase, PostgreSQL)
  va mockeado. Hay dos excepciones, que se omiten sin su variable de entorno y la CI siempre
  ejecuta. `tests/storage/test_esquema_sql.py` prueba las migraciones (funciones, RLS y
  privilegios) contra un PostgreSQL desechable:

  ```bash
  docker run -d --rm --name ot-test-pg -e POSTGRES_PASSWORD=test \
      -p 127.0.0.1:55432:5432 postgres:17-alpine
  TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:55432/postgres \
      uv run pytest tests/storage/test_esquema_sql.py
  ```

  `tests/despliegue/` prueba el stack de `compose.yaml` ya levantado. Escribe y restaura la base:
  usa siempre un proyecto aparte, con su propio `.env` y otros puertos. Con datos se niega a
  ejecutarse.

  ```bash
  python3 -m src.env --salida /tmp/prueba.env
  sed -i 's/^FRONTEND_PORT=.*/FRONTEND_PORT=18080/; s/^API_PORT=.*/API_PORT=18000/' /tmp/prueba.env
  export COMPOSE_PROJECT_NAME=ot-prueba COMPOSE_ENV_FILES=/tmp/prueba.env \
      EJECUTAR_AL_ARRANCAR=false CAPTURAS_REPO=
  docker compose up -d --build
  TEST_STACK_ENV=/tmp/prueba.env uv run pytest tests/despliegue
  docker compose down -v
  ```

  La carpeta `./copias` es la misma que usa el stack real: el test falla si ya hay copia de hoy y
  borra las que hace.
- Fechas del frontend: vitest corre en `Europe/Madrid`; en UTC los errores de
  conversión de zona no se ven.
- Usar `tmp_path` para ficheros y nunca escribir en `data/`.
