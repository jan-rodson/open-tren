# Arquitectura

Open Tren es una base de datos con tres piezas alrededor: un proceso que recoge lo que publica Renfe, una API
de solo lectura y quienes la leen, que son la web y los asistentes de IA. El porqué de cada elección está en
las [decisiones técnicas](decisiones.md).

```
  Renfe: horarios, retrasos y posiciones
        │ cada 30 s, cada minuto y cada noche
        ▼
     ingest ──── funciones SQL ────▶ db (PostgreSQL)
                                          │ rest (PostgREST), solo lectura
                                          ▼
  Navegadores, agentes  ◀── front (nginx): la web, la API y el paso a mcp ◀──▶ mcp
  y copia diaria
```

`ingest` es lo único que escribe. Todo lo demás lee por la API pública, también la copia diaria.

## Las carpetas

```
compose.yaml         Todos los servicios, para un equipo o un servidor propio
.railway/            Los mismos, en Railway
src/                 Python
├── pipeline/          Ingesta: qué se captura, cuándo, y cómo se rellenan los huecos
├── processors/        Lectura de los feeds, del GTFS y de los trazados
├── storage/           Escritura en la base, migraciones e histórico publicado
└── servidor_mcp/      Servidor MCP y la página de sus gráficos
supabase/migrations/ Esquema de la base: tablas, permisos y funciones
frontend/            Web (React), y nginx.conf
├── src/components/    Lo que se ve
├── src/hooks/         Consultas a la API
└── src/lib/           Cálculos
deploy/              HTTPS, copias de la base y su imagen para Railway
scripts/             Captura de respaldo en GitHub y trazados del mapa
tests/               Tests de Python, con las mismas carpetas que src/
```

## Los servicios

| Servicio | Qué hace | Compose | Railway |
| --- | --- | --- | --- |
| `db` | PostgreSQL de Supabase, que trae los roles de la API | ✓ | ✓ |
| `migrate` | Aplica las migraciones y termina | ✓ | Paso previo de `ingest` |
| `ingest` | Captura los datos | ✓ | ✓ |
| `rest` | PostgREST: convierte la base en una API | ✓ | ✓ |
| `mcp` | Servidor MCP | ✓ | ✓ |
| `front` | nginx: la única puerta de entrada | ✓ | ✓ |
| `copias` | Copia diaria de la base a `./copias` y, si se quiere, fuera | ✓ | En su lugar, `copia.yml` en GitHub |
| `caddy` | HTTPS. Solo con el perfil `produccion` | ✓ | Lo pone Railway |

En un equipo, `front` se ve en `127.0.0.1:8080`. En internet solo se publica `caddy` o, en Railway, el puerto
80 de `front`.

## La ingesta

`src/pipeline/scheduler.py` lanza cada tarea cuando le toca, de una en una:

| Tarea | Cada cuánto |
| --- | --- |
| Horarios (GTFS) de hoy y de los próximos 7 días | A las 03:20, hora de Madrid |
| Retrasos | 1 minuto; una copia del feed en disco, cada 15 |
| Posiciones | 30 segundos |
| Retraso en cada parada, para el mapa y las búsquedas | 5 minutos |
| Avisos de Renfe, solo a disco | 1 hora |
| Huecos: capturas que GitHub hizo mientras la ingesta estaba parada | 1 hora, si hay `CAPTURAS_REPO` |

- Un fallo se registra y la tarea se repite en su siguiente turno. `descargar()` ya ha reintentado antes los
  cortes de red y los errores del servidor.
- Las actualizaciones de viaje usan el día de servicio de `startDate` cuando Renfe lo da. Sin ese
  dato, la base lo deduce con los horarios (ADR-011).
- Las posiciones se sustituyen con una captura completa válida. Una respuesta inválida conserva
  las últimas recogidas.
- Con `PING_INGESTA_URL`, avisa a un servicio externo tras cada captura. Si deja de hacerlo, ese servicio
  te avisa a ti.

El respaldo es [`captura.yml`](../.github/workflows/captura.yml), que guarda el feed en la rama `capturas`
varias veces al día sin usar la base ni secretos (ADR-015).

## La base

| Tabla | Clave | Qué guarda |
| --- | --- | --- |
| `circulaciones` | `codigo_tren`, `fecha` | Un tren un día: horario, último retraso, si se canceló |
| `horarios` | `codigo_tren`, `fecha`, `orden` | Sus paradas, con la hora prevista y el retraso al llegar |
| `observaciones` | `codigo_tren`, `fecha`, `capturado_en` | Cada cambio de retraso o de próxima parada |
| `posiciones` | `vehiculo_id` | Dónde está ahora cada tren. Solo la última posición |
| `rutas` | `route_id` | Tipo de servicio, origen y destino |
| `paradas` | `parada_id` | Nombre y coordenadas |

Las tablas y las columnas llevan su explicación (`comment on`), que la API publica en `/rest/v1/`. Tres reglas
para no equivocarse al consultarla:

1. **`con_datos`.** Un `delay_segundos` de 0 solo quiere decir puntual si `con_datos` es verdadero: Renfe no
   informa de todos los trenes (ADR-016).
2. **`principal is null`.** El mismo tren se vende con varios números. Los demás llevan en `principal` el del
   tren: sin este filtro se cuenta varias veces (ADR-017).
3. **La fecha es la del servicio.** La que lleva `trip_id` es otra: el inicio de su calendario (ADR-011).

Las consultas útiles ya están hechas en funciones, que cualquiera puede llamar:

- `buscar_trenes`: los trenes y el retraso de cada tramo entre dos fechas, por estaciones, tipo o número.
- `destinos_desde`: a qué estaciones se llega sin transbordo.
- `cobertura`: de cuántos trenes de cada día hay datos.

Las que escriben (`cargar_dia`, `actualizar_delays`, `actualizar_posiciones`, `agrupar_numeros` y
`calcular_retrasos`) solo las puede ejecutar la ingesta. Todas las tablas tienen RLS, con una única política:
leer.

El esquema solo cambia con un archivo nuevo en `supabase/migrations/`. `src/storage/migrations.py` los aplica
en orden y apunta los aplicados.

## La API

nginx es la única puerta (`frontend/nginx.conf`, ADR-018) y PostgREST contesta detrás, en `/rest/v1/`:

- Solo GET y HEAD, sin claves (ADR-024) y siempre con el rol `anon`, que no puede escribir.
- Límite por visitante: 10 peticiones por segundo, y 1 en `buscar_trenes`, que es lo más caro.
- Caché de 10 segundos, y de 60 la búsqueda: cien visitantes con la misma pregunta son una consulta.
- La búsqueda la guardan además 4 minutos el navegador y la caché de Railway (ADR-027), así que la lista de
  trenes puede ir 5 minutos por detrás. El resto de la API no se guarda fuera de nginx.
- Hasta 1.000 filas por respuesta.

## La web

React, Vite y Tailwind, sin configuración: pide los datos a `/rest/v1/`, en su misma dirección.

- Una página: filtros, indicadores, mapa con la lista de trenes y gráficos. Todo sigue los mismos filtros.
- El mapa y los gráficos se descargan aparte. Si uno falla, lo dice en su sitio.
- Los filtros (`numero`, `origen`, `destino`, `desde`, `hasta` y `tipo`) y el tren elegido (`tren` y `fecha`)
  van en la dirección, para poder compartir lo que se ve.
- La metodología es otra página, `/metodologia`. Vite la hace al construir la web con
  `frontend/public/metodologia.md`, que también se sirve tal cual.
- El pie está en `index.html`, para que se lea sin JavaScript (ADR-025).
- Las líneas del mapa siguen la vía real. `frontend/public/trazados.json` se calcula a mano con
  `scripts/generar_trazados.py` cuando aparecen paradas o líneas nuevas (ADR-014).
- Todo sale de la propia web salvo las teselas de OpenStreetMap. Un recurso externo nuevo hay que permitirlo
  en la `Content-Security-Policy` de `frontend/nginx.conf`.

## El servidor MCP

Un cliente más de la API pública, en `/mcp` (ADR-019 y [`mcp.md`](mcp.md)). Reenvía la IP del visitante para
que nginx le aplique sus límites.

- `servidor.py`: las siete herramientas. Los errores que el agente puede corregir le dicen cómo. Están también
  en `/consulta/`, con una dirección normal, para los que no usan MCP (ADR-025).
- `api.py`: las lecturas. Guarda en memoria las estaciones y las rutas 10 minutos.
- `grafico.html`: la página de los gráficos, dentro del chat o en `/grafico` (ADR-020).

Repite dos cosas de la web, y hay que cambiarlas a la vez: los criterios de puntualidad, que están en
`frontend/src/lib/trenes.ts`, y los colores, que comprueba un test.

## Las copias

| | Qué | Dónde |
| --- | --- | --- |
| Proyecto | Un archivo por día terminado, con un CSV por tabla (ADR-022) | [Releases](https://github.com/jan-rodson/open-tren/releases), cada día |
| Servidor propio | La base entera, los últimos 7 días | `./copias` y, con `COPIAS_DESTINO`, fuera |

`make historico` carga en cualquier base los días publicados que le falten.
