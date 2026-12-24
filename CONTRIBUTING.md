# Colaborar en Open Tren

No hace falta pedir acceso ni claves: [todo corre en tu equipo](README.md#probarlo), con su propia base de
datos, y nada de lo que hagas llega a la web pública.

## Hacer un cambio

Además de Docker, necesitas [uv](https://docs.astral.sh/uv/) y Node.js 26.

```bash
make install   # una vez: dependencias de Python y de la web
make dev       # la web en http://localhost:5173, con los datos de `make up`; se recarga al guardar
make check     # estilo, tipos y tests: pásalo antes de subir nada
```

1. Crea una rama y haz el cambio. Pruébalo entero con `make up`.
2. Si cambia cómo funciona algo, actualiza su documento. Si es una decisión que alguien podría cuestionar
   dentro de un año, escribe un [ADR](docs/decisiones.md).
3. Abre el PR y cuenta qué cambia para quien usa el proyecto, qué has probado y qué no. GitHub repite las
   pruebas y levanta el proyecto entero.

## Normas

Lo que ya comprueba `make check` no se repite aquí: las reglas de ruff y basedpyright están en
`pyproject.toml`, y las de tsc y eslint, en `frontend/`.

### En general

- **Todo en español**: código, comentarios, textos, commits, PR y documentación. Se quedan como son los
  nombres que pone otro: los campos del GTFS (`trip_id`), los de una librería (`useQuery`) y los prefijos de
  [Conventional Commits](https://www.conventionalcommits.org/es/): `fix(ingesta): no perder el último tren`.
- El código dice **qué** hace; un comentario solo dice **por qué**, si no se ve.
- Nada «por si acaso»: ni opciones que nadie cambia, ni capas con una sola implementación, ni código que no
  se usa.
- Un atajo con un límite conocido se marca: `atajo: <el límite>, <cuándo cambiarlo>`.
- **Lo que no se sabe es nulo, nunca 0.** Un retraso 0 quiere decir puntual.

### Python

- Funciones antes que clases. Una clase, solo si guarda algo entre llamadas (`Almacen`, `ApiPublica`).
- Lo que llega de fuera se valida al leerlo, con los modelos de `src/models.py`. A partir de ahí ya se da por
  bueno.
- Toda descarga, con `descargar()`: pone la espera máxima, los reintentos y el `User-Agent`.
- Un ajuste solo es una variable de entorno si cambia de una instalación a otra. Si no, es una constante, en
  su módulo o en `src/config.py` si la comparten varios. Las variables se leen en `main()` y se pasan como
  argumentos.
- La ingesta es síncrona: sus tareas van de una en una. El servidor MCP usa `async` porque atiende a varios
  visitantes a la vez.
- Un error se captura donde se puede hacer algo con él. En el resto, se deja pasar.

### Base de datos

- El esquema solo cambia con un archivo nuevo en `supabase/migrations/`. Los aplicados no se tocan.
- Toda función que escriba lleva `revoke execute … from public, anon, authenticated`.
- Una tabla nueva necesita RLS, su política de lectura, un texto que la explique (`comment on`) y entrar en la
  copia diaria (`src/storage/historico.py`); un test avisa si falta algo.

### Web

- Los cálculos van en `src/lib/`, las consultas en `src/hooks/` y lo que se ve, en `src/components/`.
- La API se consulta solo con `leer()` y `leerTodas()` (`src/lib/api.ts`), por GET, para que nginx pueda
  guardar la respuesta. Se piden solo las columnas que se usan, y sus tipos están en `src/tipos.ts`.
- Una librería nueva, solo si ahorra más código del que cuesta descargarla a cada visitante.

## Tests

```bash
uv run pytest                               # los de Python que no necesitan nada más
uv run pytest tests/pipeline -k huecos      # solo algunos
cd frontend && npm test                     # los de la web
```

Los de `tests/storage/` y `tests/despliegue/` se omiten si no tienen con qué. La CI los pasa siempre.

- El nombre dice qué se comprueba y la docstring, en qué caso:
  `"""Given: un feed vacío. When: se aplica. Then: no cambia ningún retraso."""`
- Se prueba el resultado que ve alguien (lo que queda en la base, lo que lee un agente, lo que sale en la
  página), no qué función llama a cuál.
- Un fallo corregido deja un test que lo habría visto.
- Nada sale a internet: `respx` hace de Renfe y de GitHub. Los archivos van en `tmp_path`, nunca en `data/`.
- Sin esperas: los reintentos no aguardan y el tiempo se simula.

### Con una base de datos

```bash
docker run -d --rm --name ot-test-pg -e POSTGRES_PASSWORD=test \
    -p 127.0.0.1:55432:5432 postgres:17-alpine
TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:55432/postgres uv run pytest tests/storage
docker stop ot-test-pg
```

### Con el stack entero

Escriben en la base y la restauran, así que usa siempre un proyecto aparte, con su `.env` y otro puerto. Si
encuentran datos, se niegan a seguir.

```bash
python3 -m src.env /tmp/prueba.env
export COMPOSE_PROJECT_NAME=ot-prueba COMPOSE_ENV_FILES=/tmp/prueba.env \
    FRONTEND_PORT=18080 EJECUTAR_AL_ARRANCAR=false CAPTURAS_REPO=
docker compose up -d --build
TEST_STACK=1 uv run pytest tests/despliegue
docker compose down -v
```

La carpeta `./copias` es la misma que usa el stack real: el test falla si ya hay copia de hoy y borra las que
hace.

## Revisar el PR de otra persona

Lee antes los cambios: `make up` ejecuta ese código en tu equipo.

```bash
make copia                 # si tu base tiene datos que quieres conservar: el PR puede cambiarla
gh pr checkout <número>
make up
```
