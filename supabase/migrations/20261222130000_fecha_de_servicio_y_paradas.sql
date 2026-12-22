-- Fecha de servicio real, paradas intermedias e histórico de retrasos.
--
-- La fecha del `trip_id` de Renfe es el inicio del calendario del viaje, no el día en que
-- circula: `0440512026-12-20` circula cada día del 20 al 23. Además, cada GTFS publicado cambia
-- esa fecha. Lo que identifica una circulación es su código (tren + variante) y su día de
-- servicio; el `trip_id` queda como dato informativo.

-- ── Clave de las circulaciones ──
alter table public.circulaciones drop constraint circulaciones_pkey;
alter table public.circulaciones
    add primary key (codigo_tren, fecha),
    -- Parada a la que se refiere el último retraso recibido; null si aún no ha salido en el feed.
    add column proxima_parada text;

-- ── Paradas y horarios ──
create table public.paradas (
    parada_id  text primary key,
    nombre     text not null,
    latitud    double precision not null,
    longitud   double precision not null
);

create table public.horarios (
    codigo_tren text not null,
    fecha       date not null,
    orden       smallint not null,
    parada_id   text not null references public.paradas (parada_id),
    llegada     timestamp with time zone not null,
    salida      timestamp with time zone not null,
    primary key (codigo_tren, fecha, orden),
    foreign key (codigo_tren, fecha)
        references public.circulaciones (codigo_tren, fecha) on delete cascade
);

-- ── Histórico de retrasos ──
-- Una fila cada vez que cambia el retraso o la próxima parada de un tren. El feed solo informa
-- de la próxima parada: la última observación de cada una es el retraso con el que se llegó.
create table public.observaciones (
    codigo_tren    text not null,
    fecha          date not null,
    capturado_en   timestamp with time zone not null,
    parada_id      text,
    delay_segundos integer not null,
    primary key (codigo_tren, fecha, capturado_en),
    foreign key (codigo_tren, fecha)
        references public.circulaciones (codigo_tren, fecha) on delete cascade
);

alter table public.paradas enable row level security;
alter table public.horarios enable row level security;
alter table public.observaciones enable row level security;

create policy "lectura publica paradas" on public.paradas
    for select to anon, authenticated using (true);
create policy "lectura publica horarios" on public.horarios
    for select to anon, authenticated using (true);
create policy "lectura publica observaciones" on public.observaciones
    for select to anon, authenticated using (true);

-- ── Qué servicio es cada tren del feed ──
-- Llegada programada en hora de Madrid. Si es menor que la salida, llega al día siguiente.
create function public.llegada_programada(p_fecha date, p_salida time, p_llegada time)
returns timestamp
language sql
immutable
as $$
select p_fecha + p_llegada
    + case when p_llegada < p_salida then interval '1 day' else interval '0' end;
$$;

-- Día de servicio de un tren que el feed da por circulando. Un código circula casi a diario y el
-- feed no dice de qué día habla: vale el servicio cuya ventana contiene el instante, desde una
-- hora antes de salir hasta tres después de llegar. Fuera de ella son restos de otro día.
create function public.servicio_en_curso(
    p_codigo_tren text, p_delay_segundos integer, p_ahora timestamptz
)
returns date
language sql
stable
as $$
select c.fecha
from public.circulaciones as c,
     lateral (select p_ahora at time zone 'Europe/Madrid' as local) as t
where c.codigo_tren = p_codigo_tren
  and c.fecha between t.local::date - 1 and t.local::date + 1
  and t.local >= c.fecha + c.hora_salida - interval '1 hour'
  and t.local <= public.llegada_programada(c.fecha, c.hora_salida, c.hora_llegada)
      + make_interval(secs => greatest(p_delay_segundos, c.delay_segundos, 0))
      + interval '3 hours'
order by c.fecha desc
limit 1;
$$;

-- Día de servicio de una cancelación. Se publican con horas de antelación, así que no hay margen
-- antes de la salida; entre el servicio de ayer y el de hoy vale el más cercano en el tiempo.
-- Uno terminado hace más de tres horas solo se cancela si es de hoy.
-- Un tren que ya ha pasado de su origen no se cancela: o se suprime solo el final del recorrido, o
-- el aviso es para mañana y se aplicará cuando empiece el día.
create function public.servicio_cancelado(p_codigo_tren text, p_ahora timestamptz)
returns date
language sql
stable
as $$
select c.fecha
from public.circulaciones as c,
     lateral (select p_ahora at time zone 'Europe/Madrid' as local) as t,
     lateral (
         select public.llegada_programada(c.fecha, c.hora_salida, c.hora_llegada) as llegada
     ) as l
where c.codigo_tren = p_codigo_tren
  and c.fecha between t.local::date - 1 and t.local::date
  and (t.local <= l.llegada + interval '3 hours' or c.fecha = t.local::date)
  and (
      c.proxima_parada is null
      or c.proxima_parada = (
          select h.parada_id from public.horarios as h
          where h.codigo_tren = c.codigo_tren and h.fecha = c.fecha
          order by h.orden
          limit 1
      )
  )
order by greatest(c.fecha + c.hora_salida - t.local, t.local - l.llegada, interval '0'),
         c.fecha desc
limit 1;
$$;

-- ── Actualización de los viajes presentes en el feed ──
-- Solo toca circulaciones que ya existen y que cambian. Si llegan a la vez la cancelación de un
-- servicio y su retraso en una parada, el tren circula y solo se suprime parte del recorrido: gana
-- el retraso. Sin parada gana la cancelación; entre dos retrasos, el último.
drop function public.actualizar_delays(jsonb);
create function public.actualizar_delays(p_actualizaciones jsonb, p_ahora timestamptz)
returns integer
language sql
as $$
with datos as (
    select codigo_tren,
           coalesce(cancelado, false) as cancelado,
           case when cancelado then 0 else delay_segundos end as delay_segundos,
           proxima_parada,
           posicion
    from rows from (
        jsonb_to_recordset(p_actualizaciones) as (
            codigo_tren text, delay_segundos integer, cancelado boolean, proxima_parada text
        )
    ) with ordinality
        as x (codigo_tren, delay_segundos, cancelado, proxima_parada, posicion)
), con_fecha as (
    select d.*,
           case when d.cancelado
                then public.servicio_cancelado(d.codigo_tren, p_ahora)
                else public.servicio_en_curso(d.codigo_tren, d.delay_segundos, p_ahora)
           end as fecha
    from datos as d
), servicios as (
    select distinct on (codigo_tren, fecha) *
    from con_fecha
    where fecha is not null
    order by codigo_tren, fecha,
             (not cancelado and proxima_parada is not null) desc, cancelado desc, posicion desc
), nuevas_observaciones as (
    insert into public.observaciones (codigo_tren, fecha, capturado_en, parada_id, delay_segundos)
    select s.codigo_tren, s.fecha, p_ahora, coalesce(s.proxima_parada, c.proxima_parada),
           s.delay_segundos
    from servicios as s
    join public.circulaciones as c using (codigo_tren, fecha)
    where not s.cancelado
      and (c.delay_segundos, c.proxima_parada)
          is distinct from (s.delay_segundos, coalesce(s.proxima_parada, c.proxima_parada))
    on conflict do nothing
), actualizados as (
    update public.circulaciones as c
    set delay_segundos = s.delay_segundos,
        cancelado = s.cancelado,
        proxima_parada = coalesce(s.proxima_parada, c.proxima_parada),
        ausente_desde = null
    from servicios as s
    where c.codigo_tren = s.codigo_tren
      and c.fecha = s.fecha
      and (c.delay_segundos, c.cancelado, c.proxima_parada, c.ausente_desde)
          is distinct from (
              s.delay_segundos, s.cancelado, coalesce(s.proxima_parada, c.proxima_parada),
              null::timestamptz
          )
    returning 1
)
select count(*)::integer from actualizados;
$$;

-- ── Viajes que desaparecen del GTFS-RT ──
-- Igual que antes, pero los presentes se identifican por código y la segunda ausencia tiene que
-- llegar al menos 10 minutos después: con una captura por minuto, dos seguidas no prueban nada.
create or replace function public.reiniciar_delays_ausentes(
    p_presentes text[], p_ahora timestamptz
)
returns integer
language sql
as $$
with ausentes as (
    update public.circulaciones as c
    set delay_segundos = case when c.ausente_desde is null then c.delay_segundos else 0 end,
        ausente_desde = case when c.ausente_desde is null then p_ahora end
    where c.delay_segundos > 0
      and not c.cancelado
      and c.fecha >= (p_ahora at time zone 'Europe/Madrid')::date - 1
      and (
          c.ausente_desde <= p_ahora - interval '10 minutes'
          or (
              c.ausente_desde is null
              and public.llegada_programada(c.fecha, c.hora_salida, c.hora_llegada)
                  > p_ahora at time zone 'Europe/Madrid'
          )
      )
      and c.codigo_tren <> all (p_presentes)
    returning c.delay_segundos
)
select count(*) filter (where delay_segundos = 0)::integer from ausentes;
$$;

-- ── Carga del GTFS estático ──
-- Sustituye la programación de un día. Conserva lo recibido en tiempo real y borra los servicios
-- que el GTFS ya no incluye, salvo que se hayan visto en el feed.
-- Los horarios llegan en segundos desde el inicio del día de servicio, que en GTFS es el mediodía
-- menos 12 horas: así son correctos también los días de cambio de hora.
create function public.cargar_dia(p_fecha date, p_circulaciones jsonb, p_horarios jsonb)
returns integer
language plpgsql
as $$
declare
    v_inicio constant timestamptz :=
        (p_fecha + time '12:00') at time zone 'Europe/Madrid' - interval '12 hours';
    v_codigos text[];
begin
    select coalesce(array_agg(x.codigo_tren), '{}') into v_codigos
    from jsonb_to_recordset(p_circulaciones) as x (codigo_tren text);

    delete from public.circulaciones as c
    where c.fecha = p_fecha
      and c.codigo_tren <> all (v_codigos)
      and c.proxima_parada is null
      and c.delay_segundos = 0
      and not c.cancelado;

    insert into public.circulaciones as c
        (codigo_tren, fecha, trip_id, route_id, hora_salida, hora_llegada)
    select x.codigo_tren, p_fecha, x.trip_id, x.route_id, x.hora_salida, x.hora_llegada
    from jsonb_to_recordset(p_circulaciones) as x (
        codigo_tren text, trip_id text, route_id text, hora_salida time, hora_llegada time
    )
    on conflict (codigo_tren, fecha) do update
    set trip_id = excluded.trip_id,
        route_id = excluded.route_id,
        hora_salida = excluded.hora_salida,
        hora_llegada = excluded.hora_llegada
    where (c.trip_id, c.route_id, c.hora_salida, c.hora_llegada) is distinct from
          (excluded.trip_id, excluded.route_id, excluded.hora_salida, excluded.hora_llegada);

    delete from public.horarios as h
    where h.fecha = p_fecha and h.codigo_tren = any (v_codigos);

    insert into public.horarios (codigo_tren, fecha, orden, parada_id, llegada, salida)
    select x.codigo_tren, p_fecha, x.orden, x.parada_id,
           v_inicio + make_interval(secs => x.llegada),
           v_inicio + make_interval(secs => x.salida)
    from jsonb_to_recordset(p_horarios) as x (
        codigo_tren text, orden smallint, parada_id text, llegada integer, salida integer
    );

    return cardinality(v_codigos);
end;
$$;

-- ── Privilegios: solo la ingesta ejecuta estas funciones ──
revoke execute on function
    public.llegada_programada(date, time, time),
    public.servicio_en_curso(text, integer, timestamptz),
    public.servicio_cancelado(text, timestamptz),
    public.actualizar_delays(jsonb, timestamptz),
    public.cargar_dia(date, jsonb, jsonb)
from public, anon, authenticated;
grant execute on function
    public.llegada_programada(date, time, time),
    public.servicio_en_curso(text, integer, timestamptz),
    public.servicio_cancelado(text, timestamptz),
    public.actualizar_delays(jsonb, timestamptz),
    public.cargar_dia(date, jsonb, jsonb)
to service_role;
