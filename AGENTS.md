# AGENTS.md

Instrucciones para los asistentes de IA que trabajan en este repositorio. Open Tren captura la puntualidad de
los trenes de Renfe, la guarda en PostgreSQL y la enseña en una web, una API y un servidor MCP.

## Antes de cambiar nada

- [`CONTRIBUTING.md`](CONTRIBUTING.md): normas de código y de tests. **Son obligatorias** en todo lo nuevo.
- [`docs/arquitectura.md`](docs/arquitectura.md): qué hace cada pieza, las carpetas y las tablas.
- [`docs/decisiones.md`](docs/decisiones.md): por qué es así. Mira el índice antes de tocar algo que parezca
  raro.
- [`TODO.md`](TODO.md): lo pendiente.

Son documentos vivos: si un cambio los contradice, se actualizan en el mismo PR.

## Comandos

```bash
make install     # dependencias
make up          # levantar todo en http://localhost:8080 (antes, una vez: make gen-env)
make check       # estilo, tipos y tests, de Python y de la web
make             # los demás

uv run ruff check . --fix && uv run ruff format .                             # arreglar el estilo
docker compose run --rm --build migrate                                       # solo las migraciones
uv run --with osmium python -m scripts.generar_trazados --gtfs <zips>         # trazados del mapa (baja 1,5 GB)
```

## Lo que no se puede romper

**Los datos**

- Lo que no se sabe es `null`, nunca 0. Un retraso 0 solo significa puntual si `con_datos` es verdadero:
  Renfe no informa de un tercio de los viajes (ADR-016).
- El mismo tren se vende con varios números. Para contarlo una vez, `principal is null` (ADR-017).
- Un tren es `(codigo_tren, fecha)`, y la fecha es la del servicio. La que lleva `trip_id` es otra (ADR-011).
- Los criterios de puntualidad están dos veces, en `frontend/src/lib/trenes.ts` y en
  `src/servidor_mcp/servidor.py`: cambian a la vez, y con ellos sus explicaciones públicas, en
  `frontend/public/` y en el pie de `frontend/index.html` (ADR-025).

**La seguridad**

- Hacia fuera solo se lee. nginx es la única puerta y no deja escribir; ningún otro puerto se publica fuera
  de `127.0.0.1` (ADR-018). La API no tiene claves (ADR-024).
- El único secreto es la contraseña de la base. `.env` no se sube.
- Todas las tablas con RLS y sin políticas de escritura. Las funciones que escriben, cerradas a `anon`.

**El esquema**

- Solo cambia con un archivo nuevo en `supabase/migrations/`. Los aplicados no se tocan.
- Una tabla nueva entra también en la copia diaria, `src/storage/historico.py` (ADR-022), y se explica con
  `comment on` (ADR-025).

**El despliegue**

- Railway no lee `compose.yaml`: un cambio en `db`, `rest`, `front`, `ingest` o `mcp` va también en
  `.railway/railway.ts` (ADR-021). Lo que se fusiona en `main` se despliega solo.
- La caché de Railway solo mira la dirección (ADR-027). Lo que dependa de una cabecera, o no pueda ir por detrás,
  sale de nginx con `no-store`.

**La web y los gráficos**

- El mapa mantiene la atribución a OpenStreetMap, y los datos, la de Renfe.
- Sin chat con IA, sin importar CSV y sin informes en PDF: para eso está el servidor MCP (ADR-020).
- `src/servidor_mcp/grafico.html` no lleva dependencias y nunca se le insertan datos en el servidor. Tiene la
  apariencia de la web, y un test compara los colores.
