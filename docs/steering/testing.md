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
└── storage/                    # cliente Supabase, migraciones y snapshots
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
  va mockeado. La excepción es `tests/storage/test_esquema_sql.py`, que prueba las
  migraciones (funciones, RLS y privilegios) contra un PostgreSQL desechable.
  Se omite sin `TEST_DATABASE_URL`; la CI siempre lo ejecuta. En local:

  ```bash
  docker run -d --rm --name ot-test-pg -e POSTGRES_PASSWORD=test \
      -p 127.0.0.1:55432:5432 postgres:17-alpine
  TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:55432/postgres \
      uv run pytest tests/storage/test_esquema_sql.py
  ```
- Fechas del frontend: vitest corre en `Europe/Madrid`; en UTC los errores de
  conversión de zona no se ven.
- Usar `tmp_path` para ficheros y nunca escribir en `data/`.
