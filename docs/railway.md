# Open Tren en Railway

La recogida, la web y el servidor MCP corren siempre en [Railway](https://railway.com), para no perder
lo que pasa con los equipos apagados. El porqué está en el ADR-021; para un servidor propio, la guía es
[`despliegue.md`](despliegue.md).

| Servicio | Qué es | De dónde sale |
| --- | --- | --- |
| `db` | PostgreSQL, con el único volumen | `deploy/supabase/Dockerfile` |
| `rest` | PostgREST | Imagen oficial |
| `front` | nginx, con la web y la API | `frontend/` |
| `ingest` | Programador de capturas. Antes de cada despliegue aplica las migraciones | `Dockerfile` |
| `mcp` | Servidor MCP | `Dockerfile` |

Solo `front` puede tener dominio. Los demás se hablan por la red privada, `<servicio>.railway.internal`.

## La dirección pública

```bash
railway domain --service front --port 80   # crea una dirección *.up.railway.app
railway domain list --service front
railway domain delete <dirección> --service front   # deja de ser pública al momento
```

Si alguien la satura, `railway waf under-attack enable --service front --duration 1h` pide a cada
visitante que demuestre que usa un navegador. Mientras dura, los asistentes de IA no pueden entrar.

## Cambiar algo

Railway no lee `compose.yaml`. Los servicios están descritos en `.railway/railway.ts`, y lo que se
fusiona en `main` se despliega solo cuando pasa la CI, únicamente en los servicios que cambian. Los
cambios de ese archivo, en cambio, hay que aplicarlos a mano:

```bash
railway login && railway link              # una vez: proyecto open-tren, entorno production
npm ci --prefix .railway                   # una vez
railway config plan                        # enseña lo que cambiaría, sin tocar nada
railway config apply
```

La contraseña de la base (`POSTGRES_PASSWORD`, en `db`) solo está en Railway: el archivo la conserva sin
mostrarla. No es la de tu `.env`.

## La caché

Railway guarda y reparte, sin llegar a `front` y sin cobrarlo, lo que nginx marca como guardable (ADR-027): los
archivos de la web, los trazados y, durante 4 minutos, la búsqueda.

```bash
curl -sI https://<dirección>/trazados.json | grep -i x-cache   # a la segunda, HIT: ya contesta la caché
railway cdn purge all --service front                         # vaciarla
```

Lo que contesta la caché no sale en los logs de `front`.

## Vigilarlo

```bash
railway logs --service ingest              # cada minuto: «Retrasos: N trenes, N cambios»
railway metrics --all                      # memoria, procesador y disco
railway usage                              # lo gastado este periodo
```

- **Disco:** la prueba y el plan gratuito dan 0,5 GB, y la base crece unos 3 MB al día. El plan Hobby
  permite 5 GB; se amplía con `sizeMB` en `.railway/railway.ts`.
- **Reinicios:** al desplegar `db` hay unos segundos sin base. La ingesta lo registra como error y
  sigue en su siguiente captura.

## La copia

[`copia.yml`](../.github/workflows/copia.yml) publica cada día los datos de la víspera en las
[releases](https://github.com/jan-rodson/open-tren/releases) (ADR-022), aunque ese día no tuviera retrasos
conocidos. La tarea falla si no puede leer la API o si no se han recogido posiciones en la última hora.
Las posiciones recientes confirman que hay actividad de ingesta, pero no descartan cortes del fichero de
actualizaciones de viaje. GitHub avisa por correo a quien programó la tarea. La dirección se lee del secreto
`API_URL`:

```bash
gh secret set API_URL --body https://<dirección>/rest/v1    # al cambiar de dirección
gh workflow run copia.yml                                    # para no esperar
```

Si se pierde la base, con `db` ya vacía y en marcha, crea las tablas y carga los días publicados. Hace
falta una clave SSH registrada (`railway ssh keys add`):

```bash
railway ssh --service ingest -- python -m src.storage.migrations
railway ssh --service ingest -- python -m src.storage.historico
```

## Entrar en la base

No hay puerto público. Con una clave SSH registrada (`railway ssh keys add`):

```bash
railway ssh --service db -- psql -U supabase_admin -d postgres
```
