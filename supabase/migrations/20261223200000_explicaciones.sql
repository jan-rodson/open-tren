-- La base se explica sola: la API publica estos textos en /rest/v1/. Quien llegue a las tablas sin
-- leer nada antes no confundirá «no se sabe» con «puntual» ni contará dos veces un tren (ADR-025).

comment on schema public is 'Open Tren: puntualidad de los trenes de Renfe

Solo lectura y sin clave: GET a /rest/v1/ y el nombre de la tabla, con los filtros de PostgREST.
Es más fácil /consulta/, que contesta en JSON las preguntas habituales ya calculadas.
Qué significa cada cifra y qué falta: /metodologia.md

Tres reglas para no equivocarse en circulaciones:
1. con_datos=is.true para medir retrasos. Sin datos, delay_segundos vale 0 y no quiere decir puntual.
2. principal=is.null para contar cada tren una vez: Renfe vende el mismo con varios números.
3. cancelado=is.false: un tren cancelado no es ni puntual ni retrasado.

Origen de los datos: Renfe Operadora, vía Open Tren. Licencia CC BY 4.0.';

comment on table public.circulaciones is 'Un tren un día: su horario y su último retraso';
comment on column public.circulaciones.trip_id is
    'El del viaje en los horarios de Renfe. La fecha que lleva dentro no es la del día en que circula';
comment on column public.circulaciones.codigo_tren is
    'Cinco cifras del número del tren y una de variante: el AVE 03162 es el 031621';
comment on column public.circulaciones.fecha is 'Día del servicio, en hora de Madrid';
comment on column public.circulaciones.hora_salida is 'Prevista, en hora de Madrid';
comment on column public.circulaciones.hora_llegada is
    'Prevista, en hora de Madrid. Si es menor que la de salida, llega al día siguiente';
comment on column public.circulaciones.delay_segundos is
    'Último retraso conocido; negativo si va adelantado. Si con_datos es falso, no se sabe, aunque valga 0';
comment on column public.circulaciones.con_datos is 'Si Renfe ha informado del retraso de este tren';
comment on column public.circulaciones.principal is
    'Null en el número que cuenta. En los demás números del mismo tren, el codigo_tren del que cuenta';
comment on column public.circulaciones.proxima_parada is
    'La que tenía por delante cuando se recogió su último retraso. Null si aún no se ha sabido de él';
comment on column public.circulaciones.ausente_desde is
    'Desde cuándo falta en los datos en directo sin haber llegado. A los 10 minutos se da por recuperado y su retraso pasa a 0';

comment on table public.horarios is 'Las paradas de cada tren cada día';
comment on column public.horarios.orden is 'Lugar en el recorrido, desde 1';
comment on column public.horarios.llegada is 'Prevista';
comment on column public.horarios.salida is 'Prevista';
comment on column public.horarios.delay_segundos is
    'Retraso al llegar; null si no se sabe. Si se pasó por la parada sin recoger nada, se estima con las de antes y después';

comment on table public.observaciones is 'Cada cambio de retraso o de próxima parada de un tren';
comment on column public.observaciones.capturado_en is 'Cuándo se recogió';
comment on column public.observaciones.parada_id is 'Próxima parada en ese momento';

comment on table public.posiciones is 'Dónde está ahora cada tren. Solo la última posición';
comment on column public.posiciones.fecha is 'Null si el tren no está en los horarios publicados';
comment on column public.posiciones.estado is
    'STOPPED_AT si está parado en parada_id; IN_TRANSIT_TO o INCOMING_AT si va hacia ella';

comment on table public.rutas is
    'Tipo de servicio, origen y destino. Renfe da a veces varios route_id a la misma ruta';
comment on table public.paradas is 'Las estaciones y sus coordenadas';

comment on function public.buscar_trenes(date, date, text, text, text, text) is
'Trenes de un periodo y retraso medio de cada tramo

p_origen y p_destino son parada_id, en el sentido de la marcha: las horas y el retraso son los de ese trayecto.
Cada tren sale una vez. Un delay_segundos null quiere decir que no se sabe, o que está cancelado.
Sin origen, destino, tipo ni número, solo salen los trenes con datos y los cancelados.';
comment on function public.destinos_desde(text, date, date) is
    'Los parada_id a los que se llega sin transbordo desde otra parada';
comment on function public.cobertura(date, date) is
    'Trenes que ya han debido salir cada día y de cuántos hay datos. Falta un día si no se recogió nada';
