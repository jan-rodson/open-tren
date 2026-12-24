# Steering: Arquitectura

Documentación de la arquitectura del sistema.

## Flujo de datos

```
 Renfe: retrasos, posiciones, avisos y GTFS
        │  descargas
        ▼
 ┌──────────────┐  funciones SQL   ┌──────────────┐
 │    ingest    │─────────────────▶│  PostgreSQL  │
 │ (Python)     │                  └──────┬───────┘
 └──────────────┘                         │ PostgREST, solo lectura
                                          ▼
 Navegador y agentes ◀── Caddy ◀── nginx: web y API pública ◀──▶ servidor MCP
```

La ingesta es el único proceso que escribe. Todo lo que lee (la web, el servidor MCP y la copia diaria)
lo hace por la API pública.

## Componentes

### 1. Configuración (`src/config.py`, `src/env.py`)

- `src/config.py`: direcciones de Renfe, carpetas y ajustes que comparten varios módulos.
- `src/env.py`: crea `.env` a partir de `.env.example`, con una contraseña al azar para la base. Se
  ejecuta con `make gen-env`, sin instalar nada.

Cada comando lee sus variables de entorno en su `main()`; el resto del código las recibe como argumentos.

### 2. Descargas (`src/descargas.py`)

`descargar()` es la única forma de pedir algo por HTTP en la ingesta. Se identifica con el `User-Agent` del
proyecto, tiene un tiempo máximo de espera y reintenta dos veces los cortes de red y los errores del
servidor (5xx). Un 4xx falla a la primera: repetir no lo arregla.

### 3. Modelos y lectura (`src/models.py`, `src/processors/`)

- `models.py`: `Ruta`, `Parada`, `Horario`, `Viaje`, `Actualizacion` y `Posicion` (Pydantic).
- `processors/gtfs_static.py`: `leer_gtfs()` saca del ZIP las rutas, las paradas y un `Viaje` por cada día
  en que circula cada tren, según `calendar.txt` y `calendar_dates.txt`.
- `processors/gtfs_rt.py`: convierte los feeds de retrasos y de posiciones en modelos y descarta lo que
  no se entiende.
- `processors/trip_id.py`: extrae el código de tren del `trip_id` de Renfe, `<código><YYYY-MM-DD>`. Esa
  fecha es el inicio del calendario, no el día de servicio (ver ADR-011).
- `processors/trazados.py`: camino más corto por las vías de OpenStreetMap entre dos paradas (ver
  ADR-014). Solo lo usa `scripts/generar_trazados.py`.

### 4. Ingesta (`src/pipeline/`)

- `scheduler.py`: el proceso del contenedor `ingest`. Lanza cada tarea cuando le toca, de una en una:

  | Tarea | Cada cuánto |
  | --- | --- |
  | Horarios (GTFS) de hoy y los próximos 7 días | A las 03:20, hora de Madrid |
  | Retrasos | 1 minuto; una copia del feed en disco, cada 15 |
  | Posiciones | 30 segundos |
  | Retraso en cada parada (`calcular_retrasos`) | 5 minutos |
  | Avisos, a disco | 1 hora |
  | Huecos, si hay `CAPTURAS_REPO` | 1 hora |

  Un fallo se registra y la tarea se repite cuando le vuelve a tocar. Tras cada captura de retrasos correcta
  llama a `PING_INGESTA_URL`, para que un servicio externo avise si deja de hacerlo.
- `capturas.py`: qué se descarga y qué se hace con ello.
- `recuperacion.py`: aplica capturas antiguas, de la rama `capturas` o del disco, con el GTFS que estaba
  publicado cada día (ver ADR-015).

### 5. Base de datos desde Python (`src/storage/`)

- `almacen.py`: `Almacen` escribe lo que captura la ingesta, llamando a las funciones SQL (ver ADR-023).
- `migrations.py`: aplica `supabase/migrations/*.sql` en orden y apunta las aplicadas en
  `supabase_migrations.schema_migrations`. Volver a ejecutarlo no repite nada.
- `historico.py`: guarda en archivos los días que no están en las releases de GitHub, leídos de la API
  pública (lo ejecuta `.github/workflows/copia.yml`), y carga en la base los publicados que le falten
  (`make historico`). Ver ADR-022.

### 6. Herramientas (`scripts/`)

- `capturar_en_nube.sh`: guarda una captura en la rama `capturas`. Lo ejecuta
  `.github/workflows/captura.yml`; no usa la base ni secretos.
- `generar_trazados.py`: crea `frontend/public/trazados.json`. Se ejecuta a mano cuando aparecen paradas o
  líneas nuevas; el resultado se versiona.

### 7. Base de datos (`supabase/migrations/`)

Tablas en `public`:

- `rutas(route_id PK, tipo_servicio, origen_nombre, destino_nombre)`
- `paradas(parada_id PK, nombre, latitud, longitud)`
- `circulaciones((codigo_tren, fecha) PK, trip_id, route_id FK, hora_salida,
  hora_llegada, delay_segundos, proxima_parada, cancelado, ausente_desde, con_datos,
  principal, updated_at)`
- `horarios((codigo_tren, fecha, orden) PK, parada_id FK, llegada, salida, delay_segundos)`:
  el retraso es el que tenía el tren al llegar a la parada, o null si no se sabe.
- `observaciones((codigo_tren, fecha, capturado_en) PK, parada_id, delay_segundos)`:
  una fila por cada cambio de retraso o de próxima parada (ver ADR-012).
- `posiciones(vehiculo_id PK, codigo_tren, fecha, latitud, longitud, estado,
  parada_id, capturado_en)`: solo la última de cada vehículo (ver ADR-013).

`circulaciones.con_datos` dice si Renfe ha informado del tren alguna vez. Lo pone un
trigger al insertar en `observaciones`.

`circulaciones.principal` es null en los trenes y, en los demás números con los que se vende
un mismo tren, el código de este (ver ADR-017). Para no contar un tren varias veces, toda
consulta sobre `circulaciones` tiene que filtrar `principal is null`.

Funciones que usa la ingesta. Ni `anon` ni `authenticated` pueden ejecutarlas:

- `cargar_dia(date, jsonb, jsonb)`: circulaciones y horarios de un día. Al terminar llama a
  `agrupar_numeros(date)`, que rellena `principal`.
- `actualizar_delays(jsonb, timestamptz)`: retrasos, cancelaciones e histórico. Solo
  toca filas existentes y que cambian (`is distinct from`).
- `reiniciar_delays_ausentes(text[], timestamptz)`: ver ADR-009 y ADR-010.

  Ambas admiten capturas desordenadas: una antigua completa `observaciones` sin tocar el
  estado de un tren del que ya se sabe algo posterior (ver ADR-015).
- `actualizar_posiciones(jsonb, timestamptz)`: sustituye las posiciones.
- `calcular_retrasos(date)`: rellena `horarios.delay_segundos` a partir de `observaciones`. El
  programador la llama cada 5 minutos para hoy y ayer.

Funciones de solo lectura, abiertas a `anon`:

- `buscar_trenes(desde, hasta, origen, destino, tipo, numero)`: los trenes y los tramos que
  enseña la web, en un solo JSON (ver ADR-017).
- `destinos_desde(origen, desde, hasta)`: paradas a las que se llega sin transbordo.
- `cobertura(desde, hasta)`: trenes que ya han debido salir cada día y de cuántos hay datos. La usa el
  servidor MCP para distinguir un día sin ingesta de un día sin trenes.

`servicio_en_curso` y `servicio_cancelado` deciden a qué día corresponde un tren.

Reglas:

- **RLS activo** en todas las tablas. Única política: `SELECT` para `anon` y
  `authenticated`. No hay políticas de escritura.
- Índices por `fecha`, `route_id`, `(fecha, principal)`, `horarios(parada_id, fecha)` y
  parcial de retrasos > 120 s.
- Trigger `set_updated_at` en `circulaciones`.

### 8. Frontend (`frontend/`)

- React + Vite + TypeScript; en producción nginx sirve el build. No tiene configuración: los datos se piden
  a `/rest/v1/…`, en la misma dirección que la web.
- Una sola página: filtros, indicadores, mapa con la lista de trenes y gráficos. Todo sigue los mismos
  filtros. El mapa (`SeccionMapa`) y los gráficos (`Graficos`) se descargan aparte, y si uno falla lo dice
  sin tirar la página. El mapa usa Leaflet con teselas de OpenStreetMap; el tren elegido va en la dirección
  (`?tren=…&fecha=…`) y se quita al filtrar.
- Las consultas están en `src/hooks/` (con react-query), los cálculos en `src/lib/` y los tipos de los datos
  en `src/tipos.ts`.
- Los filtros de origen y destino son dos paradas cualesquiera del recorrido y se buscan
  escribiendo parte del nombre; el de número admite cualquiera de los que tiene el tren.
- Sin chat IA, sin importación CSV y sin informes en PDF (ADR-020).
- nginx pone las cabeceras de seguridad, y una dirección que no existe da un 404 (`public/404.html`). Un
  recurso externo nuevo hay que permitirlo en la `Content-Security-Policy` de `frontend/nginx.conf`. Las
  letras y todo lo demás, salvo las teselas, salen de la propia web.

### 9. Servidor MCP (`src/servidor_mcp/`)

Consulta de los datos desde agentes, en `/mcp` (ver ADR-019 y [`mcp.md`](../mcp.md)).

- `api.py`: `ApiPublica` lee de la API pública, como la web, y guarda en memoria 10 minutos las
  estaciones y las rutas. Reenvía la IP del visitante en `X-Real-IP`.
- `servidor.py`: las siete herramientas, sus respuestas (modelos Pydantic) y el arranque por HTTP, sin
  sesiones. Los errores que puede corregir el agente se lanzan como `ToolError`, con la solución.
- `grafico.html`: la página que dibuja lo que devuelven `grafico_puntualidad` y `grafico_tren`
  (ADR-020). Dentro de un chat recibe los datos del cliente (MCP Apps); abierta en `/grafico`, los pide
  a `/mcp` con los argumentos de su dirección. Su política de seguridad permite el script por su
  huella, que se calcula al arrancar. Repite los colores de `index.css` y `lib/colores.ts`, y un test
  avisa si dejan de coincidir.
- Los criterios de estado y de retraso son los de `frontend/src/lib/trenes.ts`: si cambian en un sitio, hay
  que cambiarlos en el otro.

### 10. Despliegue (`compose.yaml`, `deploy/`)

| Servicio | Qué hace | Puerto publicado |
| --- | --- | --- |
| `caddy` | HTTPS con certificado automático. Solo con el perfil `produccion` | 80 y 443 |
| `front` | nginx con la web, la API pública y el paso al servidor MCP | 8080, en `127.0.0.1` |
| `ingest` | Programador de capturas | — |
| `mcp` | Servidor MCP. nginx lo publica en `/mcp` y `/grafico` | — |
| `migrate` | Aplica las migraciones una vez y termina | — |
| `rest` | PostgREST | — |
| `db` | PostgreSQL de Supabase, que trae los roles de la API | — |
| `copias` | `pg_dump` diario a `./copias` y, opcionalmente, a un destino externo | — |

nginx es la única puerta (ADR-018). La API que da es de solo lectura y sin claves (ADR-024): solo GET y HEAD,
siempre con el rol `anon`, con límite por visitante (10 peticiones/s; 1/s en `buscar_trenes`) y caché de 10 s
(60 s la búsqueda).

Los datos están en volúmenes con nombre: `docker compose down` los conserva y `down -v` los borra.
La puesta en marcha en un servidor está en [`despliegue.md`](../despliegue.md).

En Railway corren `db`, `rest`, `front`, `ingest` y `mcp`, descritos en `.railway/railway.ts` (ADR-021 y
[`railway.md`](../railway.md)). Es la misma aplicación con otros nombres de red: `REST_HOST` y `MCP_HOST`
le dicen a nginx dónde están los demás.

## Endpoints de Datos

| Fuente        | URL                                                                                                                                                              | Formato |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| GTFS-RT       | `https://gtfsrt.renfe.com/trip_updates_LD.json`                                                                                                                  | JSON    |
| Posiciones    | `https://gtfsrt.renfe.com/vehicle_positions_LD.json`                                                                                                             | JSON    |
| Avisos        | `https://www.renfe.com/content/renfe/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/jcr:content/root/responsivegrid/rfincidentreports_co.noticeresults.json` | JSON    |
| GTFS Estático | `https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip`                                                                                                | ZIP     |

**Nota**: el GTFS-RT no contiene todos los trenes, sobre todo faltan puntuales. Desde
algún momento posterior a marzo de 2026 indica también la próxima parada de cada uno.
