# Decisiones técnicas

Por qué Open Tren es como es. Cada decisión tiene un número (ADR, *architecture decision record*), que se cita
en el código y en los demás documentos. Cuando una cambia, la antigua se queda como estaba y aquí se anota cuál
la sustituye.

| ADR | Decisión | Estado |
| --- | --- | --- |
| [001](#adr-001-uv-para-las-dependencias-de-python) | uv para las dependencias de Python | Vigente |
| [002, 003 y 005](#adr-002-adr-003-y-adr-005-clases-para-descargar) | Clases para descargar | Retiradas por 023 |
| [004](#adr-004-tipos-comprobados-con-basedpyright) | Tipos comprobados con basedpyright | Vigente |
| [006](#adr-006-monorepo-con-el-frontend-traído-de-lovable) | Monorepo con el frontend traído de Lovable | Vigente. El PDF se retiró en 020 |
| [007](#adr-007-supabase-auto-alojado-en-el-mismo-compose) | Supabase auto-alojado en el mismo compose | Cambiada por 018 y 024: solo quedan PostgreSQL y PostgREST |
| [008](#adr-008-esquema-limpio-con-rls-y-función-actualizar_delays) | Esquema limpio con RLS y función `actualizar_delays` | Vigente. El día de servicio cambió en 011 y quién escribe, en 023 |
| [009](#adr-009-viajes-ausentes-del-feed-y-métricas-solo-de-trenes-que-han-salido) | Viajes ausentes del feed y métricas solo de trenes que han salido | Cambiada por 010, 012, 016 y 026 |
| [010](#adr-010-cancelaciones-como-estado-propio-y-dos-ausencias-para-reiniciar) | Cancelaciones como estado propio y dos ausencias para reiniciar | Vigente. Lo de reiniciar se retiró en 026 |
| [011](#adr-011-el-día-de-servicio-sale-del-calendario-y-no-del-trip_id) | El día de servicio sale del calendario y no del `trip_id` | Vigente |
| [012](#adr-012-histórico-de-retrasos-por-parada) | Histórico de retrasos por parada | Vigente. Lo que falta se estima desde 015, y las ausencias se retiraron en 026 |
| [013](#adr-013-mapa-con-posiciones-en-vivo) | Mapa con posiciones en vivo | Vigente |
| [014](#adr-014-trazados-entre-paradas-calculados-con-openstreetmap) | Trazados entre paradas calculados con OpenStreetMap | Vigente |
| [015](#adr-015-capturas-de-respaldo-en-github-e-importación-de-históricos) | Capturas de respaldo en GitHub e importación de históricos | Vigente, como respaldo de 021 |
| [016](#adr-016-solo-cuentan-los-trenes-con-datos-y-el-mapa-sigue-todos-los-filtros) | Solo cuentan los trenes con datos, y el mapa sigue todos los filtros | Vigente. El retraso por tramo cambió en 017, y desde 026 solo cuentan los que han llegado |
| [017](#adr-017-un-tren-con-varios-números-cuenta-una-vez-y-se-busca-por-cualquier-trayecto) | Un tren con varios números cuenta una vez y se busca por cualquier trayecto | Vigente |
| [018](#adr-018-una-sola-puerta-de-entrada-de-solo-lectura-y-sin-los-servicios-de-supabase-que-no-se-usan) | Una sola puerta de entrada de solo lectura y sin los servicios de Supabase que no se usan | Vigente. El segundo puerto se retiró en 023 y 024, y la búsqueda se guarda más tiempo desde 027 |
| [019](#adr-019-servidor-mcp-público-sobre-la-misma-api-que-la-web) | Servidor MCP público sobre la misma API que la web | Vigente |
| [020](#adr-020-gráficos-en-el-servidor-mcp-en-lugar-de-informes-en-pdf) | Gráficos en el servidor MCP en lugar de informes en PDF | Vigente |
| [021](#adr-021-open-tren-corre-en-railway) | Open Tren corre en Railway | Vigente |
| [022](#adr-022-el-histórico-se-publica-en-las-releases-de-github) | El histórico se publica en las releases de GitHub | Vigente |
| [023](#adr-023-la-ingesta-escribe-directamente-en-la-base) | La ingesta escribe directamente en la base | Vigente |
| [024](#adr-024-una-api-pública-sin-claves) | Una API pública sin claves | Vigente |
| [025](#adr-025-los-datos-se-entienden-y-se-consultan-abriendo-una-dirección) | Los datos se entienden y se consultan abriendo una dirección | Vigente. El límite para contar un retraso cambió en 026 |
| [026](#adr-026-los-límites-de-renfe-y-el-retraso-tal-como-lo-anuncia) | Los límites de Renfe y el retraso tal como lo anuncia | Vigente |
| [027](#adr-027-menos-memoria-para-la-base-y-una-caché-delante-de-la-web) | Menos memoria para la base y una caché delante de la web | Vigente |

---

## ADR-001: uv para las dependencias de Python

**Decisión**: Las dependencias de Python se gestionan con [uv](https://docs.astral.sh/uv/) y no con pip. `uv.lock`
fija la versión de todas, también de las indirectas, así que cada equipo, la CI y los contenedores usan las
mismas.

**Fecha**: 16 de febrero de 2026

---

## ADR-002, ADR-003 y ADR-005: Clases para descargar

**Retiradas por el ADR-023**: una función, `descargar()`, hace lo mismo que aquellas clases y se identifica con
el `User-Agent` del proyecto.

---

## ADR-004: Tipos comprobados con basedpyright

**Decisión**: basedpyright en modo estricto para detectar errores de tipo antes de ejecutar. En los tests y los
scripts es más laxo, porque manejan datos sin tipo (`pyproject.toml`).

**Fecha**: 15 de febrero de 2026

---

## ADR-006: Monorepo con el frontend traído de Lovable

**Contexto**: El proyecto estaba repartido entre `open-tren` (Python),
`opentren` (dashboard React generado con Lovable) y un worktree con un
dashboard en Streamlit.

**Decisión**: Unificar todo en `open-tren`. El historial de `opentren` se
integró en `frontend/` con `git subtree`. El chat con IA, la importación CSV y
el resumen IA del PDF se eliminaron: dependían de servicios externos, abrían
escritura en la base o no eran necesarios. La importación CSV se sustituye por
la ingesta automática.

**Consecuencias**:

- Un solo `git clone` contiene dashboard, ingesta y esquema.
- El PDF se calcula en el navegador con los datos ya cargados.
- Front y back se versionan y evolucionan juntos.

**Fecha**: 21 de diciembre de 2026

---

## ADR-007: Supabase auto-alojado en el mismo compose

> **Cambiado en parte**: de Supabase solo quedan PostgreSQL y PostgREST (ADR-018), y ni la web ni la API
> llevan claves ni configuración (ADR-024).

**Contexto**: El proyecto Supabase en la nube usado para desarrollo dejó de
resolver y la consigna es desplegar todo con `docker compose up`.

**Decisión**: Levantar Supabase auto-alojado (tag v1.26.08) en el mismo
`compose.yaml`, sin edge functions, con los datos en volúmenes con nombre y la
configuración de Kong/PostgreSQL en `deploy/supabase/volumes/`. Añadir
`psycopg[binary]` para aplicar migraciones directamente contra PostgreSQL. La
configuración del frontend se inyecta en tiempo de ejecución como `/env.js`
(`window.__ENV__`) para no cocer URLs en la imagen.

**Consecuencias**:

- `docker compose up -d` levanta front, ingesta, base y API sin pasos manuales.
- Las migraciones (`supabase/migrations/*.sql`) se aplican solas en el servicio
  `migrate` y se registran en `supabase_migrations.schema_migrations`.
- Las claves del `.env` se generan con `make gen-env`; no se commitean.
- El entorno local ya no depende de un proyecto externo.

**Fecha**: 21 de diciembre de 2026

---

## ADR-008: Esquema limpio con RLS y función `actualizar_delays`

**Contexto**: El esquema anterior tenía políticas de escritura abiertas y la
ingesta hacía upsert de actualizaciones que podían crear filas inexistentes.
Además, el feed GTFS-RT de Renfe publica servicios ya finalizados, que si se
aplican tal cual dejan retrasos falsos.

**Decisión**:

- Una sola migración base (`20261221120000_init.sql`) con `rutas` y
  `circulaciones`.
- RLS activo: solo política `SELECT` para `anon` y `authenticated`; ninguna de
  escritura. La ingesta usa `service_role`.
- Función SQL `actualizar_delays(jsonb)` que solo actualiza filas existentes y
  no reescribe retrasos sin cambios (`is distinct from`), con `EXECUTE`
  revocado a `public`, `anon` y `authenticated`.
- `filtrar_vigentes()` en `src/processors/gtfs_rt.py` descarta las
  actualizaciones de servicios finalizados. **(Sustituido por ADR-011.)**

**Consecuencias**:

- El navegador solo puede leer; no hay escritura abierta.
- Un `trip_id` desconocido nunca crea una fila vacía.
- Menos escrituras innecesarias y sin retrasos de servicios pasados.

**Fecha**: 21 de diciembre de 2026

---

## ADR-009: Viajes ausentes del feed y métricas solo de trenes que han salido

> **Corrección (ADR-016):** el feed también informa de trenes puntuales. Los que faltan son
> trenes de los que Renfe no informa nunca, y ya no cuentan en las métricas.

**Contexto**: El GTFS-RT de Renfe solo publica trenes con retraso o incidencia.
Un tren que recupera la puntualidad desaparece del feed y conservaba para siempre
su último retraso; pero los que terminan también desaparecen. Además, la base
contiene los viajes de los próximos siete días con retraso 0, y el dashboard los
contaba como trenes puntuales.

**Decisión**:

- Tras cada captura en vivo, `reiniciar_delays_ausentes(text[], timestamptz)` pone
  a 0 los viajes ausentes que **aún no han alcanzado su llegada programada**. Los
  ausentes después de esa hora conservan el último retraso conocido.
  (Desde ADR-010 hacen falta dos ausencias; desde ADR-012, separadas 10 minutos.)
- No se reinicia nada si el feed llega sin viajes (se trata como un fallo de Renfe)
  ni al reprocesar un snapshot antiguo.
- El dashboard y el PDF solo cuentan trenes cuya salida programada ya ha pasado, en
  hora de Madrid. Sin fecha final elegida, la consulta acaba hoy y,
  sin fecha inicial, abarca los últimos 30 días (`DIAS_POR_DEFECTO`). La tabla muestra
  los que no han salido como «Programado».
- `anon` y `authenticated` solo tienen el privilegio `SELECT`: RLS no protege
  `TRUNCATE`.

**Consecuencias**:

- Un tren que se recupera después de su llegada programada conserva un retraso que
  puede ser algo mayor que el real: el feed no permite distinguirlo.
- Si un viaje falta en una captura y vuelve en la siguiente, recupera su retraso.

**Fecha**: 21 de diciembre de 2026

---

## ADR-010: Cancelaciones como estado propio y dos ausencias para reiniciar

**Contexto**: Los trenes cancelados llegan en el GTFS-RT como `CANCELED` sin
retraso, se guardaban con retraso 0 y contaban como puntuales (21 en una sola
captura del 21 de diciembre). Además, un feed incompleto bastaba para borrar los
retrasos de todos los trenes que faltaran en él.

**Decisión**:

- `circulaciones.cancelado` guarda la cancelación. Si el feed trae a la vez el
  retraso y la cancelación de un viaje, gana la cancelación **(cambiado en
  ADR-011)**. Que un cancelado
  desaparezca del feed no lo reactiva; que reaparezca como `SCHEDULED`, sí.
- Los cancelados no entran en las métricas de puntualidad, los gráficos ni el top 10
  del PDF. Se muestran aparte: indicador «Cancelados», etiqueta en la tabla y una
  frase en el PDF.
- El retraso de un viaje ausente se pone a 0 en la **segunda captura seguida** en la
  que falta. La primera, que debe ocurrir antes de su llegada programada, solo se
  anota en `circulaciones.ausente_desde`.
- El dashboard recarga los datos cada 5 minutos con la página abierta.

**Consecuencias**:

- Un tren recuperado tarda una captura más (15 minutos) en verse puntual.
- Dos feeds incompletos seguidos aún podrían borrar un retraso real; vuelve en cuanto
  el tren reaparece en el feed.

**Fecha**: 22 de diciembre de 2026

---

## ADR-011: El día de servicio sale del calendario y no del `trip_id`

**Contexto**: Se creía que la fecha del `trip_id` era la del viaje. Es la de inicio de
su calendario en `calendar.txt`: el mismo identificador sirve para todos los días en
que circula el tren, y cambia cada vez que Renfe publica un GTFS. Como consecuencia se
cargaban 270 circulaciones al día en lugar de unas 1.500, y `filtrar_vigentes()`
descartaba por «finalizados» trenes que estaban circulando.

**Decisión**:

- Los viajes de cada día se calculan con `calendar.txt` y `calendar_dates.txt`.
- La clave de `circulaciones` es `(codigo_tren, fecha)`. `trip_id` queda como dato.
- Si una actualización de viaje trae `startDate`, se aplica al día de servicio que indica. Renfe
  empezó a incluirlo en diciembre de 2026 y puede mandar cancelaciones del mismo número para
  días distintos en una sola captura.
- En las capturas que no traen esa fecha, la decide la base: un retraso es del
  servicio que está entre una hora antes de su salida y tres horas después de su llegada
  (con su retraso); una cancelación, del servicio más cercano de ayer u hoy.
- Si un tren llega a la vez como cancelado y con retraso en una parada, circula y solo
  se suprime parte del recorrido: no se marca como cancelado. Tampoco si la cancelación
  llega cuando ya ha pasado de su origen. (Visto el 22 de diciembre: el Alicante–Santander
  04143 iba por Aranjuez con el final del recorrido suprimido.)

**Consecuencias**:

- Los datos anteriores al 22 de diciembre de 2026 están incompletos y no se pueden
  reconstruir del todo.
- Las variantes de un tren (`044051`, `044052`) siguen contando como viajes distintos.
  **(Cambiado en ADR-017.)**
- Los trenes especiales (`SPECIAL_…`), que no están en el GTFS, se ignoran.
- Las paradas suprimidas no se guardan: en el mapa aparecen como pendientes.

**Fecha**: 22 de diciembre de 2026

---

## ADR-012: Histórico de retrasos por parada

**Contexto**: Solo se guardaba el último retraso, así que no se podía ver cómo cambia
durante el viaje. El feed informa únicamente de la próxima parada de cada tren.

**Decisión**:

- `horarios` guarda las paradas de cada circulación y `observaciones`, una fila cada vez
  que cambia el retraso o la próxima parada. La última observación de una parada es el
  retraso con el que se llegó a ella.
- El GTFS-RT se captura cada minuto en lugar de cada 15, para no saltarse paradas. Los
  snapshots en disco siguen siendo cada 15 minutos.
- Con capturas tan seguidas, dos ausencias ya no prueban nada: la segunda tiene que
  llegar al menos 10 minutos después de la primera para poner el retraso a 0.

**Consecuencias**:

- Puede faltar el dato de una parada si dos están a menos de un minuto o el feed se salta
  alguna. **(Cambiado en ADR-015: se estima entre las dos paradas vecinas y se marca con
  «≈». Antes de la primera observación sigue siendo «sin dato».)**

**Fecha**: 22 de diciembre de 2026

---

## ADR-013: Mapa con posiciones en vivo

**Contexto**: Renfe publica en VehiclePositions la posición de los trenes en circulación.

**Decisión**:

- Se captura cada 30 segundos y solo se guarda la última posición de cada vehículo: el
  histórico útil ya está en `observaciones`.
- El feed repite cada vehículo por cada variante de su viaje; se queda la que está en el
  GTFS, indica la próxima parada y tiene el recorrido más largo.
- La cabecera del feed va una hora atrasada: se usa la hora de captura. El mapa no
  muestra posiciones de más de 10 minutos.
- Leaflet con las teselas públicas de OpenStreetMap: sin claves ni registro.
- El mapa va en la página principal, bajo los indicadores. Con un tren elegido se pinta
  el recorrido entero: cada tramo con el color del retraso al final de ese tramo y, en
  claro, lo que falta con el retraso previsto.

**Consecuencias**:

- Las teselas públicas son para un uso moderado. Si el sitio tiene mucho tráfico hay que
  cambiar de proveedor (la URL está en `MapaTrenes.tsx`).

**Fecha**: 22 de diciembre de 2026

---

## ADR-014: Trazados entre paradas calculados con OpenStreetMap

**Contexto**: El GTFS de Renfe no incluye `shapes.txt`. La herramienta habitual, pfaedle,
genera un trazado por viaje, pero los `trip_id` cambian con cada publicación y habría que
rehacerlo todo continuamente.

**Decisión**:

- `scripts/generar_trazados.py` calcula el camino más corto por las vías entre cada par de
  **paradas consecutivas**, que son estables. Los servicios AV prefieren la vía de alta
  velocidad y los demás, la convencional.
- El resultado (`frontend/public/trazados.json`, unos 1.450 tramos y 250 KB) se versiona y
  se sirve como un archivo estático.
- Si falta un tramo, el mapa dibuja la línea recta.

**Consecuencias**:

- Hay que volver a ejecutar el script cuando haya paradas o líneas nuevas.
- Faltan 27 pares, de líneas cortadas por obras o del extranjero.
- El dato derivado queda bajo ODbL y exige atribuir a OpenStreetMap.

**Fecha**: 22 de diciembre de 2026

---

## ADR-015: Capturas de respaldo en GitHub e importación de históricos

**Contexto**: El feed no tiene histórico y la ingesta corre en un equipo que se suspende:
entre el 21 y el 22 de diciembre de 2026 estuvo parada más de la mitad del tiempo. Había además 775
capturas de febrero y marzo sin cargar, hechas con un workflow que se eliminó.

**Decisión**:

- `captura.yml` guarda el feed comprimido (unos 3 KB) en la rama huérfana `capturas`, y
  el GTFS estático una vez por semana. No necesita secretos ni acceso a la base.
- La ingesta consulta la rama cada hora y aplica las capturas de los últimos 7 días que no
  había aplicado: son los días cuya programación ya está cargada. Para huecos más largos
  está el comando `python -m src.pipeline.recuperacion`.
- Las funciones SQL admiten capturas desordenadas. Si hay una observación posterior del
  mismo tren, la antigua solo completa el histórico.
- Las capturas de febrero y marzo no dicen la próxima parada: se deduce del horario más el
  retraso.
- Entre dos paradas observadas se interpola el retraso, marcado como estimado.

**Alternativas**:

- *Artifacts*, como antes: caducan a los 90 días y descargarlos exige credenciales.
- Un bucle continuo en Actions para capturar cada minuto: no es para lo que están sus
  ejecutores. La solución de fondo es un equipo siempre encendido.

**Consecuencias**:

- GitHub retrasa u omite ejecuciones: la copia tiene menos detalle que la ingesta y puede
  perderse algún tren corto entero.
- GitHub desactiva los workflows programados tras 60 días sin actividad en el repositorio,
  avisando por correo; se reactivan en la pestaña Actions.
- Los programados solo se ejecutan desde la rama principal.
- Con la cadencia real, la rama crece unos 80 MB al año.

**Fecha**: 22 de diciembre de 2026

---

## ADR-016: Solo cuentan los trenes con datos, y el mapa sigue todos los filtros

**Contexto**: Un tercio de los viajes del GTFS no aparece en el feed y contaba como puntual. No es
que vayan en hora: Renfe informa de unos trenes casi todos los días y de otros, casi ninguno. El 11 de
marzo de 2026 faltaban 493 de 1.540 viajes: 216 eran el mismo tren con otro número, 192 no aparecen
ningún día y 85 cabían entre dos capturas
([qué falta y por qué](../frontend/public/metodologia.md#qué-falta-y-qué-puede-fallar)). Además, el mapa
ignoraba las fechas elegidas y la página tenía dos listas de trenes.

**Decisión**:

- `circulaciones.con_datos` marca los trenes de los que Renfe ha informado. El dashboard solo
  pide esos y los cancelados: ni las métricas, ni los gráficos, ni el PDF, ni la lista
  incluyen el resto.
- El mapa pinta en líneas el retraso medio de cada tramo con los filtros y las fechas
  elegidos, y en puntos los trenes de ahora si el periodo incluye hoy.
- Ese retraso se guarda sumado por día y ruta en `retrasos_tramo`. **(Cambiado en ADR-017: se
  guarda por parada en `horarios`.)**
- Una sola lista, junto al mapa, con los trenes de ahora y los del periodo. Sustituye a la
  tabla del final de la página.

**Consecuencias**:

- En febrero y marzo, el porcentaje con más de 2 minutos de retraso pasa del 49 % al 74 %.
- Los trenes que aún no han salido ya no se listan, **salvo si se buscan (ADR-017)**.
- El mapa va hasta 5 minutos por detrás de los retrasos individuales.
- Un tren que aparece en el feed con varios números sigue contando varias veces. **(Resuelto
  en ADR-017.)**

**Fecha**: 22 de diciembre de 2026

---

## ADR-017: Un tren con varios números cuenta una vez y se busca por cualquier trayecto

**Contexto**: Renfe vende el mismo tren con varios números: el AVANT 34262 Figueres–Barcelona es
el AVE 03162 Figueres–Madrid. Casi uno de cada cuatro viajes del GTFS es otro número de un tren
que ya está, y algunos contaban varias veces. Además, solo se podía filtrar por el origen y el
destino del tren, que quien compra un billete entre dos paradas intermedias no conoce.

**Decisión**:

- Un número pertenece a otro tren si **todas** sus paradas están en él a la misma hora, con 5
  minutos de margen. El principal es el de recorrido más largo y, a igualdad, el de código menor.
  Lo calcula `agrupar_numeros` con cada GTFS y lo guarda en `circulaciones.principal`.
- Los demás números se conservan, con sus horarios, para poder buscarlos. Lo que el feed diga de
  ellos se aplica al principal, salvo las cancelaciones: que se deje de vender un tramo no cancela
  el tren.
- El dashboard pide los trenes y los tramos a `buscar_trenes`. Origen y destino son dos paradas
  cualesquiera, en ese orden; las horas, el retraso y las líneas del mapa son los de esa parte
  del viaje. Por tipo o número, el trayecto es el del número que coincide.
- `horarios.delay_segundos` guarda el retraso al llegar a cada parada, y sustituye a
  `retrasos_tramo`, que no permitía separar los trenes que van de una parada a otra.
- Quien busca un número o un trayecto ve también los trenes sin datos o que aún no han salido.
  Siguen sin contar en las métricas.

**Alternativas**:

- Juntar por las cinco primeras cifras: hay números iguales con recorridos distintos, y trenes
  iguales con números distintos.
- Borrar los números secundarios: haría falta otra tabla para buscarlos y el GTFS los trae cada día.

**Consecuencias**:

- Dos trenes que comparten solo parte del recorrido, como los que se separan a mitad de camino,
  siguen siendo dos.
- El margen de 5 minutos sale de los datos de febrero, marzo y diciembre: por debajo, los casos
  revisados eran el mismo tren; desde 7 minutos aparecen los que circulan uno detrás de otro.
- Con un mes de datos (20.000 trenes, 5 MB) la búsqueda sin filtros tarda entre 1 y 3 s, según el
  equipo; con filtros, menos de 1 s. La función tiene un límite propio de 15 s, en lugar de los
  3 s de `anon`. Para periodos de muchos meses habría que volver a resumir.

**Fecha**: 22 de diciembre de 2026

---

## ADR-018: Una sola puerta de entrada de solo lectura y sin los servicios de Supabase que no se usan

**Contexto**: Para publicar el dashboard hacía falta HTTPS, copias y proteger la API. El stack tenía
13 servicios, siete de ellos sin uso (Auth, Realtime, Storage, imgproxy, meta, Studio y Supavisor), y
exponía Kong con el panel de administración y la API completa: quien tuviera la clave de servicio
podía escribir desde internet, y nada limitaba las consultas caras.

**Decisión**:

- De Supabase quedan PostgreSQL y PostgREST. Se quita también Kong: el nginx que ya sirve la web
  hace de puerta de entrada.
- El puerto 80 de nginx es lo único que se publica en internet: la web y la API de solo lectura.
  Rechaza lo que no sea GET o HEAD y quita `Authorization`, así que PostgREST atiende siempre como
  `anon`. Una clave de servicio filtrada no sirve de nada desde fuera.
- La ingesta y las herramientas locales usan otro puerto, publicado solo en `127.0.0.1`. **(Ya no existe:
  ADR-023 y ADR-024.)**
- Límite de peticiones por visitante y caché corta en nginx. Las funciones se piden por GET para que
  la caché sirva: la búsqueda de un mes baja de casi 1 s a 20 ms cuando alguien la acaba de hacer.
- HTTPS con Caddy, en el mismo `compose.yaml` y activado por perfil: local y servidor solo se
  distinguen en el `.env`.
- Copia diaria con `pg_dump`, comprobada al hacerla, y opcionalmente fuera del equipo con rclone. La
  CI hace una copia, borra los datos y la restaura en cada PR.
- La ingesta y las copias llaman a una dirección externa mientras funcionan. Así también se detecta
  que el servidor entero se ha caído.

**Alternativas**:

- Dejar Kong y proteger Studio: más memoria, más imágenes que actualizar y un panel de
  administración en internet para nada.
- Supabase en la nube o Amplify: varias veces más caro y la ingesta, que corre cada 30 s, seguiría
  necesitando un servidor. **(Revisado el 29 de diciembre de 2026:** Amplify estrenó en noviembre un plan de
  0 $ con base de datos, pero solo la deja encendida unas 200 horas al mes y la nuestra recibe datos cada
  minuto. El de pago costaría 26,50 $ al mes, el [ejemplo de AWS](https://aws.amazon.com/amplify/pricing/) con
  una petición por minuto.**)**
- Publicar imágenes y desplegar solo al fusionar: sin servidor aún no se puede probar. Con uno, se
  actualiza con `make desplegar`.

**Consecuencias**:

- El stack pasa de 13 a 6 servicios (7 en el servidor) y usa unos 300 MB de memoria.
- Los datos se conservan al actualizar: el volumen y los roles de la base son los mismos.
- Ya no hay Studio; se consulta con `make psql`.
- Los datos que ve un visitante pueden ir 10 s por detrás, o un minuto en la búsqueda.
- Tras la red de Docker por defecto, los visitantes IPv6 compartirían el límite. Por eso el dominio
  solo se publica en IPv4.

**Fecha**: 22 de diciembre de 2026

---

## ADR-019: Servidor MCP público sobre la misma API que la web

**Contexto**: Los datos tienen que poder consultarse desde agentes. La API REST ya es pública, pero un
agente tendría que conocer las tablas, los trenes repetidos (ADR-017) y que un retraso 0 puede querer
decir que no se sabe (ADR-016), y leería miles de filas para calcular una media.

**Decisión**:

- Un servidor MCP en `/mcp`, sin cuenta ni clave, con herramientas de solo lectura pensadas para
  preguntas, no para tablas. Las medias y los porcentajes los calcula el servidor.
- Es un cliente más de la API pública: no lleva claves ni entra en la base. Reenvía la IP del visitante
  y nginx le aplica los mismos límites y la misma caché que a la web.
- Un retraso desconocido es `null`, los trenes sin datos se cuentan aparte y `dias_sin_datos` dice
  cuándo estuvo parada la ingesta. Para esto último se añade la función `cobertura`.
- Un argumento ambiguo o fuera de rango da un error que explica cómo corregirlo, con las opciones.
- SDK oficial (`mcp`), sin sesiones ni conexiones abiertas: cada petición se atiende y se olvida.
- No se comprueba la cabecera `Origin`, aunque la especificación lo pide. Protege servidores locales con
  datos privados; aquí todo es público, no hay sesión, y Claude avisa de que una comprobación estricta
  rechaza sus conexiones.

**Alternativas**:

- Dar al servidor acceso directo a PostgreSQL y una herramienta de SQL libre: más flexible, pero
  cualquiera podría lanzar consultas muy caras, y las respuestas ignorarían las reglas de los datos.
- Un repositorio aparte: tendría que seguir los cambios del esquema desde fuera.

**Consecuencias**:

- Un contenedor más, de unos 100 MB, con la misma imagen que la ingesta.
- Los criterios de puntualidad están en Python y en TypeScript, y deben cambiar a la vez.
- Los usuarios de Claude en la web llegan desde las mismas direcciones y comparten el límite. Si se queda
  corto, habrá que dar a `/mcp` uno propio.
- No incluye los avisos de Renfe, que aún no se guardan en la base.

**Fecha**: 22 de diciembre de 2026

---

## ADR-020: Gráficos en el servidor MCP en lugar de informes en PDF

**Contexto**: La web generaba un informe en PDF fijo, con dos librerías que eran un tercio de lo que
descargaba cada visitante. Con el servidor MCP (ADR-019), un informe se le puede pedir a un asistente
con las preguntas de cada uno; le faltaba poder enseñar gráficos.

**Decisión**:

- Se retira el PDF de la web, y también el menú de la cabecera, que solo tenía una página.
- Dos herramientas nuevas: `grafico_puntualidad` y `grafico_tren`. Devuelven las cifras, ya resumidas, y
  un enlace. No aceptan datos de quien llama: solo dibujan lo que hay en la base.
- Una sola página, `grafico.html`, los dibuja en los dos sitios: dentro del chat, con la extensión oficial
  MCP Apps, y en `/grafico`, para los clientes que no la tienen (Claude Code, entre otros).
- `/grafico` es igual para todo el mundo: la página pide los datos a `/mcp` con lo que dice su dirección y
  los escribe como texto. El servidor no guarda gráficos ni mete en el HTML nada que venga de fuera.
- La misma apariencia que la web: colores, letra, tipo de gráfico y tema. Los colores van repetidos en la
  página, porque el chat no puede cargar los estilos de la web, y un test comprueba que coinciden.
- HTML, CSS y JavaScript sin dependencias. De fuera solo vienen las letras de la web, desde Google Fonts; si
  el cliente las bloquea, se ve con la letra del sistema.
- Cada tipo de servicio tiene un color fijo. Antes, la web se lo daba a algunos por orden de aparición y
  cambiaba con los filtros.
- Lo que no se sabe se ve: un día sin datos es un hueco con su explicación, y sin ningún dato hay un
  error, no un gráfico vacío.

**Alternativas**:

- Devolver una imagen: muchos clientes no se la enseñan a la persona o la dejan plegada, no se puede leer
  con un lector de pantalla y obliga a llevar una librería de dibujo en el servidor.
- Enlazar al dashboard con los filtros puestos: no dibuja las comparaciones que se piden y no se ve dentro
  del chat.

**Consecuencias**:

- La web baja de 525 a 327 kB comprimidos.
- Quien quiera un documento tiene que imprimir la web o pedírselo a un asistente.
- Abrir un enlace cuenta como una búsqueda en el límite del visitante.

**Fecha**: 22 de diciembre de 2026

---

## ADR-021: Open Tren corre en Railway

**Contexto**: Renfe no publica histórico: lo que no se captura se pierde. La ingesta corría en un equipo
que se apaga, y el respaldo de GitHub Actions (ADR-015), previsto cada 10 minutos, se ejecutó 4 veces
en 18 horas. Medido con las capturas de cada minuto del 22 y 23 de diciembre, con una cada 10 minutos
se ve el 98 % de los trenes; con una cada 5 horas, el 31 %.

**Decisión**:

- La base, PostgREST, nginx, la ingesta y el servidor MCP corren siempre en Railway. Solo nginx puede
  tener una dirección pública, a su puerto 80.
- La IP del visitante viaja en `X-Real-IP`. El proxy de Railway lo escribe siempre él; en
  `X-Forwarded-For` añade la suya al final, y nginx habría aplicado un mismo límite a todos. Caddy y el
  servidor MCP usan ya la misma cabecera.
- Se usan las mismas imágenes que en local. Solo la base tiene un Dockerfile propio, porque Railway no
  monta archivos, su volumen no está vacío y mide 0,5 GB: el WAL se limita a 96 MB.
- La configuración está en `.railway/railway.ts`, el formato que sustituye a `railway.json`. Un test
  comprueba que las versiones de las imágenes coinciden con las de `compose.yaml`.
- `compose.yaml` no cambia: sigue sirviendo para desarrollar y para un servidor propio.
- La captura de GitHub se queda como respaldo.

**Alternativas**:

- Forzar GitHub Actions con un reloj externo: sus condiciones lo reservan para producir, probar y
  publicar el software del repositorio.
- Un VPS: más memoria y disco por un precio parecido, a cambio de mantener el sistema.

**Consecuencias**:

- La ingesta de cada equipo es independiente: lo que se captura en local no llega a Railway ni al revés.
- El proceso de la ingesta lleva en Railway la contraseña de la base, que en local solo tiene `migrate`:
  allí las migraciones son un paso previo del mismo servicio.
- La prueba gratuita dura 30 días o 5 $. Después hace falta el plan Hobby, 5 $ al mes.

**Fecha**: 23 de diciembre de 2026

---

## ADR-022: El histórico se publica en las releases de GitHub

**Contexto**: Lo recogido solo estaba en el volumen de Railway, que se borra 30 días después de acabarse
el saldo. Las tendencias a largo plazo son lo que aporta valor, y un día perdido no se puede volver a
pedir a Renfe.

**Decisión**:

- `copia.yml` lee cada día la API pública y sube los días que falten a la release `datos-<mes>`: un
  archivo por día de servicio, con un CSV por tabla. Son unos 130 KB al día, 50 MB al año.
- Un día se publica una vez, cuando ha terminado, y no se sustituye. Si la base se vacía o se estropea, lo
  guardado sigue intacto.
- La tarea falla, y GitHub avisa por correo, si no hay posiciones de la última hora o no hay datos
  de ayer. Renfe dejó de incluir el retraso el 29 de diciembre de 2026. Las posiciones recientes
  sirven como señal de actividad y se copian también días programados sin observaciones de retraso.
  Esta señal no detecta un fallo que afecte solo a las actualizaciones de viaje.
- `make historico` carga los días que falten, cada uno en su transacción. Los archivos llevan los nombres
  de las columnas, así que los antiguos se cargan aunque una migración añada otras.

**Alternativas**:

- *Artifacts*: caducan a los 90 días.
- `pg_dump` desde Railway, como hace `copias` en un servidor propio: habría que abrir la base a internet
  o guardar allí una clave con permiso para escribir en el repositorio.
- Backblaze B2 o Cloudflare R2: otra cuenta y otra clave que cuidar.

**Consecuencias**:

- Se puede perder como mucho lo del día en curso y lo de la víspera.
- Cualquiera puede descargar el histórico. Son los mismos datos que ya da la web.
- Si se cierra la dirección pública no hay copia. Está en el secreto `API_URL` del repositorio para que
  no salga en los registros, que son públicos: al cambiar de dominio hay que cambiarlo.
- GitHub retrasa u omite las ejecuciones programadas: la copia de las 7:23 UTC salía hacia las 15, y de las
  capturas de respaldo, que son cada 10 minutos, lanza una cada 4 a 8 horas. Por eso se intenta cada 10
  minutos, de 7 a 22 UTC: así se sabe antes si la recogida se ha parado. Si una se retrasa hasta la
  madrugada no copia nada, porque aún pueden estar llegando trenes de la víspera.
- Las tareas programadas se desactivan tras 60 días sin actividad en el repositorio.
- Para rehacer un día, por ejemplo tras importar capturas suyas, hay que borrar su archivo de la release.
  La siguiente ejecución lo publica otra vez.

**Fecha**: 23 de diciembre de 2026

---

## ADR-023: La ingesta escribe directamente en la base

**Contexto**: La ingesta escribía por la API REST con una clave de servicio. Para eso nginx servía la API
completa en un segundo puerto, y cada despliegue de la web cortaba la recogida uno o dos minutos. PostgREST
cancelaba además a los 8 s cualquier escritura. Y leer el GTFS con gtfs-kit y pandas ocupaba más de la mitad de
la memoria de un proceso que corre las 24 horas y se paga por uso.

**Decisión**:

- La ingesta se conecta a PostgreSQL con la misma dirección que las migraciones, `DATABASE_URL`, y llama a las
  mismas funciones SQL que antes.
- El GTFS se lee con la biblioteca estándar: son seis tablas en CSV dentro de un ZIP.
- Todo es síncrono. Las tareas ya iban de una en una: `async` no aportaba nada.
- Los intervalos son constantes del código. Como variables de entorno nadie los cambiaba, y con menos de una
  captura por minuto se pierden paradas (ADR-012).
- Se retiran los comandos para lanzar una captura a mano, porque el programador las lanza todas al arrancar, y
  los datos de ejemplo, porque `make historico` carga días reales con sus fechas.

**Alternativas**:

- Un usuario de la base solo para la ingesta: podría hacer menos, pero es otra contraseña que crear y cuidar
  en cada instalación, y el proceso no atiende a nadie de fuera. En Railway ya llevaba la de `postgres`
  (ADR-021).

**Consecuencias**:

- Publicar la web ya no interrumpe la recogida.
- La imagen baja de 875 a 288 MB, y las librerías de Python, de 83 a 50. El contenedor usa de 70 a 82 MB de
  memoria en vez de 100, y ya no llega a 200 al cargar los horarios.
- Los datos no cambian. Comprobado antes de fusionarlo: con dos días de capturas de marzo, los 1.231 trenes,
  sus 2.777 observaciones y sus 11.596 paradas salen iguales que con el código anterior.

**Fecha**: 23 de diciembre de 2026

---

## ADR-024: Una API pública sin claves

**Contexto**: Desde que la ingesta escribe directamente en la base (ADR-023), por la API solo se lee, y lo que
se lee es público. Aun así quedaban las claves de Supabase: un secreto para firmarlas, una clave «anónima» que
nginx tiraba antes de llegar a PostgREST y otra de servicio que ya nadie usaba. Para hacérselas llegar a la web
había un archivo generado al arrancar (`/env.js`), un segundo puerto con la API completa y una librería
pensada para sesiones, archivos y tiempo real.

**Decisión**:

- La API no tiene claves. PostgREST arranca sin secreto con el que validarlas y atiende a todo el mundo como
  `anon`, que solo puede leer. La única contraseña del sistema es la de la base.
- Se retira el puerto 8000. Para desarrollar, Vite pide los datos al stack en marcha.
- La web lee con `fetch`, sin configuración: los datos están en su misma dirección.

**Alternativas**:

- Mantener la clave pública «por si acaso»: no protege nada, porque va en el navegador de cualquiera, y obliga
  a explicarla, a generarla y a copiarla en cada instalación.

**Consecuencias**:

- Consultar la API desde fuera es una petición normal: ni registro ni cabeceras.
- `.env` pasa de 15 variables a 8, y desplegar la web no necesita ninguna.
- Si algún día hace falta que alguien escriba por la API, habrá que volver a poner un secreto y abrirlo en
  nginx, que hoy rechaza todo lo que no sea leer.

**Fecha**: 23 de diciembre de 2026

---

## ADR-025: Los datos se entienden y se consultan abriendo una dirección

**Contexto**: Con el servidor MCP (ADR-019) un asistente de IA contesta bien, pero alguien tiene que haberlo
conectado antes. Sin él, el asistente solo sabe abrir páginas, casi siempre sin ejecutar JavaScript, y no
encontraba nada: la portada llegaba vacía, la metodología estaba repartida por la documentación interna y las
tablas de la API no avisaban de que un retraso 0 puede ser que no se sabe. A las personas les faltaba lo mismo:
de dónde salen los datos y qué significa cada cifra.

**Decisión**:

- **Las mismas herramientas, con una dirección**: `/consulta/<herramienta>?<argumentos>` contesta en JSON y
  `/consulta/` las explica todas. Es el servidor MCP llamándose a sí mismo: ni otro cálculo ni otra lista.
- **Los errores van con el código 200** y dicen cómo corregir la dirección. Con otro código, muchos asistentes
  solo ven el número. Un argumento que no existe también es un error: si se ignorase, la respuesta parecería la
  que se ha pedido.
- **`/llms.txt`**, una guía corta con direcciones listas para abrir. Muchos asistentes solo abren las que han
  visto escritas. Un test comprueba que todas contestan.
- **Una página de metodología**, `/metodologia`. Se escribe en `frontend/public/metodologia.md`, que también se
  sirve tal cual. Explica las fuentes, cada cifra, lo que falta y en qué se diferencia de las de Renfe.
- **Lo esencial se lee sin JavaScript**: el pie de la portada está en `index.html` y no en React.
- **Los gráficos llevan sus datos en una tabla** desplegable, para quien no ve el dibujo.
- **Las tablas se explican solas**: sus textos (`comment on`) salen en `/rest/v1/`.

**Alternativas**:

- Generar la web entera en el servidor: mucho más complicado para enseñar lo mismo que `/consulta/`.
- Contestar en Markdown en lugar de JSON: habría que escribir cada respuesta otra vez, y JSON lo leen todos.

**Consecuencias**:

- Ningún servicio nuevo. `/consulta/` comparte con la web los límites por visitante.
- El criterio de los 2 minutos se explica también en `metodologia.md`, `llms.txt` y el pie de la portada: si
  cambia, hay que cambiarlo ahí.
- Desde el navegador, otra web no puede leer los datos: no se ha abierto el acceso entre sitios (CORS), que un
  asistente no necesita.

**Fecha**: 23 de diciembre de 2026

---

## ADR-026: Los límites de Renfe y el retraso tal como lo anuncia

**Contexto**: Que un tren contase como retrasado con más de 2 minutos era un criterio nuestro, que no se podía
comparar con nada. Renfe da en su
[informe mensual](https://grupo.renfe.com/es/es/gobierno-y-transparencia/puntualidad-en-los-servicios/nota-metodologica-informe-puntualidad)
los trenes que llegan con menos de 5, 15, 30 y 60 minutos. Y tres reglas no aguantaban una revisión con los datos:

- Un tren retrasado que faltaba 10 minutos en el feed pasaba a 0, como si se hubiera recuperado (ADR-009, 010 y
  012). Pero los puntuales desaparecen igual de pronto: el 25 % lo hace más de 15 minutos antes de llegar, y entre
  los retrasados, del 17 al 23 %. En 28 días se habían puesto a 0 1.171 trenes de 21.050, 570 de ellos con 5
  minutos o más.
- Un tren contaba en cuanto salía, con un retraso que todavía podía cambiar.
- Los adelantos imposibles, de horas, contaban en las medias.

**Decisión**:

- **Retrasado es llegar con 5 minutos o más**, y las franjas del mapa, de las listas y del gráfico de distribución
  son las de Renfe. Renfe da minutos enteros, así que no hay nada entre «menos de 5» y «5 o más».
- **Solo cuentan los trenes que ya han llegado**: los que han pasado su hora de llegada más el retraso.
- **El retraso de un tren es el último que anunció Renfe.** Ya no se pone ninguno a 0. Las cifras prefieren el de la
  última parada, si se llegó a anunciar: después Renfe puede seguir con el mismo número fuera de su recorrido. Solo es
  distinto en 28 trenes de 21.036.
- **Un adelanto de 30 minutos o más es un fallo** y queda sin datos. Casi siempre es el primer valor, antes de que el
  tren salga. Entre los retrasos finales no hay ninguno entre los 19 y los 30 minutos de adelanto.
- Lo que se estima en una parada va en minutos enteros, como lo que da Renfe.
- `calcular_retrasos` rehace también el retraso de cada tren, para que todos los días sigan las mismas reglas: los ya
  guardados y los que se cargan del histórico publicado.
- La web da la media y la mediana: unos pocos trenes con horas de retraso suben mucho la primera.
- A quien quiera los datos se le ofrecen dos maneras: preguntar, en `/consulta/` o con las mismas herramientas por MCP,
  y descargar un archivo por día. `/rest/v1/` sigue abierta, porque de ella leen la web, el servidor MCP y la copia
  diaria, pero ya solo se explica en la documentación técnica.

**Alternativas**:

- Contar solo los trenes de los que se sabe algo hasta la última parada: su retraso es más seguro, pero son los que van
  mejor. El 23 de diciembre llegaron con 5 minutos o más el 57 %, y de los que se dejan de ver antes, el 71 %.

**Consecuencias**:

- Las cifras cambian: en febrero y marzo, un 67 % de los trenes llegó con 5 minutos o más, donde antes se daba un 74 %
  con más de 2.
- Siguen sin coincidir con las de Renfe, que mide la llegada con un sistema interno. Del 23 de febrero al 8 de marzo
  llegaron con menos de 5 minutos, según Renfe y según Open Tren: AVE y larga distancia, 48 % y 28 %; Avant, 77 % y
  56 %; regionales y media distancia, 45 % y 30 %. Entonces se recogía cada 30-60 minutos.
- Por la mañana, las cifras de «hoy» tardan en aparecer: hasta que llega el primer tren no hay nada que contar.
- Los archivos publicados antes de este cambio llevan los retrasos con las reglas antiguas.

**Fecha**: 24 de diciembre de 2026

---

## ADR-027: Menos memoria para la base y una caché delante de la web

**Contexto**: Railway cobra la memoria que ocupa cada servicio, se use o no, y los datos que salen a internet. Sin
visitas se iban 5,80 $ al mes: 2,30 $ la base, 1,60 $ la ingesta, 1,10 $ el servidor MCP y 0,80 $ lo demás. Cada visita
descarga además unos 2,6 MB: con unas 27.000 al mes se llegaría al tope de gasto, 10 $, y se pararía todo, también la
recogida.

**Decisión**:

- **La base reserva 32 MB en lugar de 128 y no carga las extensiones** que trae activadas la imagen de Supabase y aquí
  no se usan. Son dos opciones de arranque, `shared_buffers` y `shared_preload_libraries`, en `compose.yaml` y en
  Railway. En una copia con 32 días de datos pasa de unos 200 MB a menos de 80, y las búsquedas y la carga de un día
  tardan lo mismo.
- **La caché de Railway reparte lo que se pide igual muchas veces**, sin llegar a nginx y sin cobrarlo. Qué se guarda y
  cuánto lo dice nginx con `Cache-Control`: los archivos de la web, los trazados un día y la búsqueda 4 minutos, que
  con el que ya la guardaba nginx son 5.
- **Lo que se guarda solo depende de la dirección**, porque esa caché no mira nada más. La búsqueda no hace caso de las
  cabeceras de quien pide: contesta siempre en JSON, y sin las cabeceras `Content-Range` y `Vary` de PostgREST, con
  las que Railway no la guardaba. El resto de la API y el servidor MCP llevan `no-store`: sin él, Railway guardaría 2
  horas las respuestas en CSV, y la copia diaria (ADR-022) leería datos viejos.

**Alternativas**:

- Apagar el servidor MCP mientras nadie lo usa: ahorra 1 $ al mes, pero la primera pregunta de un asistente puede
  fallar.
- Cargar los horarios en un proceso aparte, para que la ingesta devuelva esa memoria: ahorra 0,50 $ al mes.
- Cloudflare: otra cuenta, y la IP del visitante llegaría por otra cabecera.

**Consecuencias**:

- Se calcula un gasto de unos 4,60 $ al mes sin visitas y de 7 $ con 100.000, en lugar de 5,80 $ y 21 $. Falta
  comprobarlo en Railway.
- Al abrir la web, las cifras y la lista de trenes pueden ir 5 minutos por detrás. Con ella abierta se renuevan cada
  5, como antes. La posición y el detalle de cada tren siguen al día.
- La búsqueda ya no se puede pedir en CSV en `/rest/v1/`.

**Fecha**: 29 de diciembre de 2026
