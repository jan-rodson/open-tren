# La recogida en Railway

La ingesta corre siempre en [Railway](https://railway.com), para no perder lo que pasa con los equipos
apagados. De momento está solo la recogida: la web y el servidor MCP aún no son públicos. El porqué
está en el ADR-021; para un servidor propio, la guía es [`despliegue.md`](despliegue.md).

| Servicio | Qué es | De dónde sale |
| --- | --- | --- |
| `db` | PostgreSQL, con el único volumen | `deploy/supabase/Dockerfile` |
| `rest` | PostgREST | Imagen oficial |
| `front` | nginx. La ingesta escribe por su puerto interno 8000 | `frontend/` |
| `ingest` | Programador de capturas. Antes de cada despliegue aplica las migraciones | `Dockerfile` |

Ninguno tiene dominio ni puerto público: se hablan por la red privada, `<servicio>.railway.internal`.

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

## Entrar en la base

No hay puerto público. Con una clave SSH registrada (`railway ssh keys add`):

```bash
railway ssh --service db -- psql -U supabase_admin -d postgres
```
