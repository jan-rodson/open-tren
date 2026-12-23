# Tests

```bash
make check                                  # todo: tests, estilo y tipos, de Python y del frontend
uv run pytest                               # los de Python que no necesitan nada más
uv run pytest tests/pipeline -k huecos      # solo algunos
cd frontend && npm test
```

La CI los ejecuta todos en cada PR, también los que en local se omiten.

## Qué se prueba y dónde

| Carpeta | Qué prueba | Qué necesita |
| --- | --- | --- |
| `tests/processors/` | Lectura de los feeds, del GTFS y de los trazados | — |
| `tests/pipeline/` | Capturas, programador y recuperación de huecos | — |
| `tests/servidor_mcp/` | Lo que lee un agente, también en los errores | — |
| `tests/storage/` | Migraciones, funciones SQL, permisos, escritura e histórico | Un PostgreSQL desechable |
| `tests/despliegue/` | El stack en marcha: puertos, permisos, límites y copias | El stack levantado |
| `frontend/src/**/*.test.ts(x)` | Componentes, consultas y cálculos de la web | — |

### Con una base de datos

```bash
docker run -d --rm --name ot-test-pg -e POSTGRES_PASSWORD=test \
    -p 127.0.0.1:55432:5432 postgres:17-alpine
TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:55432/postgres uv run pytest tests/storage
docker stop ot-test-pg
```

### Con el stack entero

Escriben en la base y la restauran, así que usa siempre un proyecto aparte, con su `.env` y otros puertos. Si
encuentran datos, se niegan a seguir.

```bash
python3 -m src.env --salida /tmp/prueba.env
sed -i 's/^FRONTEND_PORT=.*/FRONTEND_PORT=18080/; s/^API_PORT=.*/API_PORT=18000/' /tmp/prueba.env
export COMPOSE_PROJECT_NAME=ot-prueba COMPOSE_ENV_FILES=/tmp/prueba.env \
    EJECUTAR_AL_ARRANCAR=false CAPTURAS_REPO=
docker compose up -d --build
TEST_STACK_ENV=/tmp/prueba.env uv run pytest tests/despliegue
docker compose down -v
```

La carpeta `./copias` es la misma que usa el stack real: el test falla si ya hay copia de hoy y borra las que
hace.

## Normas

- El nombre dice qué se comprueba y la docstring, en qué caso:
  `"""Given: un feed vacío. When: se aplica. Then: no cambia ningún retraso."""`
- Se prueba el resultado que ve alguien (lo que queda en la base, lo que lee un agente, lo que sale en la
  página), no qué función llama a cuál.
- Un fallo corregido deja un test que lo habría visto.
- Nada sale a internet. `respx` hace de Renfe y de GitHub, y `create_autospec(Almacen)`, de la base cuando lo
  que se prueba es otra cosa.
- Los archivos, en `tmp_path`; nunca en `data/`.
- Sin esperas: los reintentos no aguardan y el tiempo se simula.
- Los del frontend corren en `Europe/Madrid`: en UTC no se verían los errores al convertir fechas.
