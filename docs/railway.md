# Open Tren en Railway

La recogida, la web y el servidor MCP corren siempre en [Railway](https://railway.com), para no perder
lo que pasa con los equipos apagados. El porqué está en el ADR-021; para un servidor propio, la guía es
[`despliegue.md`](despliegue.md).

| Servicio | Qué es | De dónde sale |
| --- | --- | --- |
| `db` | PostgreSQL, con el único volumen | `deploy/supabase/Dockerfile` |
| `rest` | PostgREST | Imagen oficial |
| `front` | nginx, con la web y la API. La ingesta escribe por su puerto interno 8000 | `frontend/` |
| `ingest` | Programador de capturas. Antes de cada despliegue aplica las migraciones | `Dockerfile` |
| `mcp` | Servidor MCP | `Dockerfile` |

Solo `front` puede tener dominio. Los demás se hablan por la red privada, `<servicio>.railway.internal`.

## La dirección pública

```bash
railway domain --service front --port 80   # crea una dirección *.up.railway.app
railway domain list --service front
railway domain delete <dirección> --service front   # deja de ser pública al momento
```

El puerto es **siempre el 80**. El 8000 es la API completa, sin límites por visitante.

Si alguien la satura, `railway waf under-attack enable --service front --duration 1h` pide a cada
visitante que demuestre que usa un navegador. Mientras dura, el servidor MCP no funciona.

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

Hay cuatro valores que solo están en Railway y que el archivo conserva sin mostrarlos:
`POSTGRES_PASSWORD` en `db`, `PGRST_JWT_SECRET` en `rest`, `SUPABASE_KEY` en `ingest` y
`VITE_SUPABASE_PUBLISHABLE_KEY` en `front`. Los tres últimos van juntos: las claves están firmadas con
el secreto. No son los de tu `.env`; `make gen-env` enseña cómo se generan.

## Vigilarlo

```bash
railway logs --service ingest              # cada minuto: «Tiempo real: N actualizaciones»
railway metrics --all                      # memoria, procesador y disco
railway usage                              # lo gastado este periodo
```

- **Disco:** la prueba y el plan gratuito dan 0,5 GB, y la base crece unos 3 MB al día. El plan Hobby
  permite 5 GB; se amplía con `sizeMB` en `.railway/railway.ts`.
- **Reinicios:** al desplegar `db` hay unos segundos sin base. La ingesta lo registra como error y
  sigue en su siguiente captura.

## La copia

[`copia.yml`](../.github/workflows/copia.yml) publica cada mañana los datos de la víspera en las
[releases](https://github.com/jan-rodson/open-tren/releases) (ADR-022). Si la recogida se para o la web no
responde, falla y GitHub manda un correo a quien programó la tarea. Lee la dirección del secreto `API_URL`:

```bash
gh secret set API_URL --body https://<dirección>/rest/v1    # al cambiar de dirección
gh workflow run copia.yml                                    # para no esperar a mañana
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
