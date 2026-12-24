# Convenciones de código

Lo que ya comprueban las herramientas no se repite aquí. `make check` pasa ruff (formato, imports, nombres y
docstrings), basedpyright en modo estricto, tsc y eslint; sus reglas están en `pyproject.toml` y en
`frontend/`.

## Idioma

Todo en español: código, comentarios, docstrings, textos de la web, commits, PR y documentación. Se quedan
como son los nombres que pone otro: los campos del GTFS (`trip_id`, `route_id`), los de una librería
(`useQuery`) y los prefijos de [Conventional Commits](https://www.conventionalcommits.org/es/).

```
feat(mapa): enseñar la próxima parada
fix(ingesta): no perder el último tren del día
```

## En general

- El código dice **qué** hace; un comentario solo dice **por qué**, si no se ve.
- Nada «por si acaso»: ni opciones que nadie cambia, ni capas con una sola implementación, ni código que no
  se usa.
- Un atajo con un límite conocido se marca: `atajo: <el límite>, <cuándo cambiarlo>`.
- **Lo que no se sabe es nulo, nunca 0.** Un retraso 0 quiere decir puntual (ADR-016).

## Python

- Funciones antes que clases. Una clase, solo si guarda algo entre llamadas (`Almacen`, `ApiPublica`).
- Lo que llega de fuera se valida al leerlo, con los modelos de `src/models.py`. A partir de ahí ya se da por
  bueno.
- Toda descarga, con `descargar()`: pone la espera máxima, los reintentos y el `User-Agent`.
- Un ajuste solo es una variable de entorno si cambia de una instalación a otra. Si no, es una constante, en su
  módulo o en `src/config.py` si la comparten varios.
- Las variables de entorno se leen en `main()` y se pasan como argumentos.
- La ingesta es síncrona: sus tareas van de una en una. El servidor MCP usa `async` porque atiende a varios
  visitantes a la vez.
- Un error se captura donde se puede hacer algo con él. En el resto, se deja pasar.

```python
def elegir_gtfs(archivos: Iterable[Path], dia: date) -> Path:
    """GTFS vigente un día: el último publicado hasta entonces o, si no hay, el más antiguo.

    Args:
        archivos: ZIP con la fecha de descarga en el nombre (`google_transit_20260217_….zip`).
        dia: Día de servicio.

    Raises:
        ValueError: Si alguno no lleva la fecha en el nombre.
    """
```

## SQL

- El esquema solo cambia con una migración nueva en `supabase/migrations/`. Las aplicadas no se tocan.
- Toda función que escriba lleva `revoke execute … from public, anon, authenticated`.
- Una tabla nueva necesita RLS, su política de lectura y entrar en la copia diaria
  (`src/storage/historico.py`); un test avisa si falta.

## Frontend

- Sin `any`: los tipos de los datos están en `src/tipos.ts`.
- La API se consulta solo con `leer()` y `leerTodas()` (`src/lib/api.ts`), por GET, para que nginx pueda
  guardar la respuesta. Se piden solo las columnas que se usan.
- Los cálculos van en `src/lib/`, las consultas en `src/hooks/` y lo que se ve, en `src/components/`.
  `components/ui/` son piezas sueltas (desplegable, calendario…) con el aspecto de la web.
- Una librería nueva solo si ahorra más código del que cuesta descargarla a cada visitante.
- No se vuelven a añadir el chat con IA, la importación de CSV ni los informes en PDF sin cambiar antes las
  [decisiones](decisiones.md).
