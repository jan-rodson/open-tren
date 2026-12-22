-- Un mismo tren se vende con varios números: se agrupan para contarlo una vez y se puede buscar
-- por cualquiera de ellos o por dos paradas cualesquiera de su recorrido.

alter table public.circulaciones
    -- Código del tren al que pertenece este número; null si es el principal, que es el que cuenta.
    add column principal text;
create index circulaciones_principal_idx on public.circulaciones (fecha, principal)
where principal is not null;

alter table public.horarios
    -- Retraso al llegar a la parada; null si no se sabe. Lo rellena `calcular_retrasos`.
    add column delay_segundos integer;
create index horarios_parada_idx on public.horarios (parada_id, fecha);

-- ── Números de un mismo tren ──
-- Un número es de otro tren si todas sus paradas están en él a la misma hora: el AVANT
-- Figueres–Barcelona es el primer tramo del AVE Figueres–Madrid. Se admiten 5 minutos de diferencia,
-- porque los horarios de ambos no siempre se redondean igual, y no se mira ni la llegada a la
-- primera parada ni la salida de la última. Dos trenes que comparten solo una parte del recorrido,
-- como los que se separan a mitad de camino, son distintos.
create function public.agrupar_numeros(p_fecha date)
returns integer
language plpgsql
as $$
declare
    v_total integer;
begin
    with numeros as materialized (
        select codigo_tren, count(*) as paradas, max(orden) as ultima
        from public.horarios
        where fecha = p_fecha
        group by codigo_tren
    ), contenidos as materialized (
        select n.codigo_tren as numero, t.codigo_tren as tren, t.paradas
        from numeros as n
        join public.horarios as hn on hn.fecha = p_fecha and hn.codigo_tren = n.codigo_tren
        join public.horarios as ht
            on ht.fecha = p_fecha
            and ht.parada_id = hn.parada_id
            and (
                hn.orden = 1
                or ht.llegada between hn.llegada - interval '5 min' and hn.llegada + interval '5 min'
            )
            and (
                hn.orden = n.ultima
                or ht.salida between hn.salida - interval '5 min' and hn.salida + interval '5 min'
            )
        join numeros as t on t.codigo_tren = ht.codigo_tren
        -- A igual recorrido, el principal es el de código menor.
        where (t.paradas, n.codigo_tren) > (n.paradas, t.codigo_tren)
        group by n.codigo_tren, n.paradas, t.codigo_tren, t.paradas
        having count(*) = n.paradas
    ), elegidos as (
        select distinct on (c.numero) c.numero, c.tren
        from contenidos as c
        where not exists (select 1 from contenidos as otro where otro.numero = c.tren)
        order by c.numero, left(c.numero, 5) = left(c.tren, 5) desc, c.paradas desc, c.tren
    )
    update public.circulaciones as c
    set principal = e.tren
    from public.circulaciones as antes
    left join elegidos as e on e.numero = antes.codigo_tren
    where antes.fecha = p_fecha
      and c.codigo_tren = antes.codigo_tren
      and c.fecha = antes.fecha
      and c.principal is distinct from e.tren;

    get diagnostics v_total = row_count;
    return v_total;
end;
$$;

-- Igual que antes, pero al terminar agrupa los números del día.
create or replace function public.cargar_dia(
    p_fecha date, p_circulaciones jsonb, p_horarios jsonb
)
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

    perform public.agrupar_numeros(p_fecha);
    return cardinality(v_codigos);
end;
$$;

-- ── Tiempo real ──
-- Igual que antes, pero el retraso de cualquiera de sus números se guarda en el tren principal. Si
-- el feed trae varios, vale el suyo. Que se cancele uno de los otros no cancela el tren.
create or replace function public.actualizar_delays(p_actualizaciones jsonb, p_ahora timestamptz)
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
), con_tren as (
    select coalesce(c.principal, f.codigo_tren) as codigo_tren, f.fecha, f.cancelado,
           f.delay_segundos, f.proxima_parada, f.posicion, c.principal is null as propio
    from con_fecha as f
    join public.circulaciones as c using (codigo_tren, fecha)
    where c.principal is null or not f.cancelado
), elegidos as (
    select distinct on (codigo_tren, fecha) *
    from con_tren
    order by codigo_tren, fecha,
             (not cancelado and proxima_parada is not null) desc, propio desc, cancelado desc,
             posicion desc
), servicios as (
    select e.codigo_tren, e.fecha, e.cancelado, e.delay_segundos,
           coalesce(e.proxima_parada, deducida.parada_id, c.proxima_parada) as proxima_parada,
           anterior.parada_id as parada_anterior,
           anterior.delay_segundos as delay_anterior,
           exists (
               select 1 from public.observaciones as o
               where o.codigo_tren = e.codigo_tren
                 and o.fecha = e.fecha
                 and o.capturado_en > p_ahora
           ) as superado
    from elegidos as e
    join public.circulaciones as c using (codigo_tren, fecha)
    left join lateral (
        select h.parada_id from public.horarios as h
        where not e.cancelado
          and h.codigo_tren = e.codigo_tren
          and h.fecha = e.fecha
          and h.llegada + make_interval(secs => e.delay_segundos) >= p_ahora
        order by h.orden
        limit 1
    ) as deducida on true
    left join lateral (
        select o.parada_id, o.delay_segundos from public.observaciones as o
        where o.codigo_tren = e.codigo_tren
          and o.fecha = e.fecha
          and o.capturado_en <= p_ahora
        order by o.capturado_en desc
        limit 1
    ) as anterior on true
), nuevas_observaciones as (
    insert into public.observaciones (codigo_tren, fecha, capturado_en, parada_id, delay_segundos)
    select codigo_tren, fecha, p_ahora, proxima_parada, delay_segundos
    from servicios
    where not cancelado
      and (delay_anterior, parada_anterior) is distinct from (delay_segundos, proxima_parada)
    on conflict do nothing
), actualizados as (
    update public.circulaciones as c
    set delay_segundos = s.delay_segundos,
        cancelado = s.cancelado,
        proxima_parada = s.proxima_parada,
        ausente_desde = null
    from servicios as s
    where c.codigo_tren = s.codigo_tren
      and c.fecha = s.fecha
      and not s.superado
      and (c.delay_segundos, c.cancelado, c.proxima_parada, c.ausente_desde)
          is distinct from (
              s.delay_segundos, s.cancelado, s.proxima_parada, null::timestamptz
          )
    returning 1
)
select count(*)::integer from actualizados;
$$;

-- Igual que antes, pero un tren está presente si lo está cualquiera de sus números.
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
      and c.principal is null
      and c.fecha between (p_ahora at time zone 'Europe/Madrid')::date - 1
                      and (p_ahora at time zone 'Europe/Madrid')::date
      and (
          c.ausente_desde <= p_ahora - interval '10 minutes'
          or (
              c.ausente_desde is null
              and public.llegada_programada(c.fecha, c.hora_salida, c.hora_llegada)
                  > p_ahora at time zone 'Europe/Madrid'
          )
      )
      and c.codigo_tren <> all (p_presentes)
      and not exists (
          select 1 from public.circulaciones as otro
          where otro.fecha = c.fecha
            and otro.principal = c.codigo_tren
            and otro.codigo_tren = any (p_presentes)
      )
      and not exists (
          select 1 from public.observaciones as o
          where o.codigo_tren = c.codigo_tren
            and o.fecha = c.fecha
            and o.capturado_en > p_ahora
      )
    returning c.delay_segundos
)
select count(*) filter (where delay_segundos = 0)::integer from ausentes;
$$;

-- Igual que antes, pero la posición es la del tren principal.
create or replace function public.actualizar_posiciones(p_posiciones jsonb, p_ahora timestamptz)
returns integer
language plpgsql
as $$
declare
    v_total integer;
begin
    delete from public.posiciones as p
    where not exists (
        select 1 from jsonb_to_recordset(p_posiciones) as x (vehiculo_id text)
        where x.vehiculo_id = p.vehiculo_id
    );

    insert into public.posiciones as p
        (vehiculo_id, codigo_tren, fecha, latitud, longitud, estado, parada_id, capturado_en)
    select distinct on (x.vehiculo_id)
           x.vehiculo_id, coalesce(c.principal, x.codigo_tren), s.fecha, x.latitud, x.longitud,
           x.estado, x.parada_id, p_ahora
    from jsonb_to_recordset(p_posiciones) as x (
        vehiculo_id text, codigo_tren text, latitud double precision, longitud double precision,
        estado text, parada_id text
    )
    cross join lateral (
        select public.servicio_en_curso(x.codigo_tren, 0, p_ahora) as fecha
    ) as s
    cross join lateral (
        select count(*) as paradas from public.horarios as h
        where h.codigo_tren = x.codigo_tren and h.fecha = s.fecha
    ) as h
    left join public.circulaciones as c on c.codigo_tren = x.codigo_tren and c.fecha = s.fecha
    order by x.vehiculo_id, s.fecha is null, x.parada_id is null, h.paradas desc, x.codigo_tren
    on conflict (vehiculo_id) do update
    set codigo_tren = excluded.codigo_tren,
        fecha = excluded.fecha,
        latitud = excluded.latitud,
        longitud = excluded.longitud,
        estado = excluded.estado,
        parada_id = excluded.parada_id,
        capturado_en = excluded.capturado_en;

    get diagnostics v_total = row_count;
    return v_total;
end;
$$;

-- ── Retraso en cada parada ──
-- Sustituye al resumen por tramo y ruta: para buscar entre dos paradas hace falta el de cada tren.
drop function public.retraso_por_tramo(date, date, text, text, text);
drop function public.resumir_tramos(date);
drop table public.retrasos_tramo;

-- Rellena `horarios.delay_segundos` en los trenes de un día. El retraso de una parada es el de su
-- última observación; si se pasó sin observar, se interpola entre las dos observadas más cercanas.
create function public.calcular_retrasos(p_fecha date)
returns integer
language plpgsql
as $$
declare
    v_total integer;
begin
    -- La ingesta y una importación pueden rehacer el mismo día a la vez.
    perform pg_advisory_xact_lock(hashtext('calcular_retrasos'), p_fecha - date '2000-01-01');

    with ultimas as (
        select distinct on (codigo_tren, parada_id) codigo_tren, parada_id, delay_segundos
        from public.observaciones
        where fecha = p_fecha and parada_id is not null
        order by codigo_tren, parada_id, capturado_en desc
    ), pasos as (
        select c.codigo_tren, h.orden,
               case when not c.cancelado then u.delay_segundos end as delay_segundos,
               -- Numeran los huecos: comparten número las paradas con la misma observada al lado.
               count(u.delay_segundos) over (
                   partition by c.codigo_tren order by h.orden
               ) as hueco_antes,
               count(u.delay_segundos) over (
                   partition by c.codigo_tren order by h.orden desc
               ) as hueco_despues
        from public.circulaciones as c
        join public.horarios as h using (codigo_tren, fecha)
        left join ultimas as u using (codigo_tren, parada_id)
        where c.fecha = p_fecha
    ), extremos as (
        select codigo_tren, orden,
               max(delay_segundos) over antes as delay_antes,
               max(orden) filter (where delay_segundos is not null) over antes as orden_antes,
               max(delay_segundos) over despues as delay_despues,
               max(orden) filter (where delay_segundos is not null) over despues as orden_despues
        from pasos
        window antes as (partition by codigo_tren, hueco_antes),
               despues as (partition by codigo_tren, hueco_despues)
    ), retrasos as (
        -- Antes de la primera observada y después de la última no se sabe: sale null.
        select codigo_tren, orden,
               delay_antes + (delay_despues - delay_antes) * (orden - orden_antes)
                   / greatest(orden_despues - orden_antes, 1) as delay_segundos
        from extremos
    )
    update public.horarios as h
    set delay_segundos = r.delay_segundos
    from retrasos as r
    where h.codigo_tren = r.codigo_tren
      and h.fecha = p_fecha
      and h.orden = r.orden
      and h.delay_segundos is distinct from r.delay_segundos;

    get diagnostics v_total = row_count;
    return v_total;
end;
$$;

-- ── Búsqueda ──
-- Trenes de un periodo por paradas, tipo y número, y retraso medio de los tramos que recorren.
-- Devuelve un solo JSON, y no filas, porque PostgREST las corta de mil en mil.
--
-- `p_origen` y `p_destino` son dos paradas cualesquiera del recorrido, en ese orden: los horarios,
-- el retraso y los tramos son los de esa parte del viaje. El tipo y el número pueden ser los de
-- cualquiera de los que tiene el tren; el recorrido es entonces el de ese número.
-- Sin filtros solo salen los trenes de los que se sabe algo.
create function public.buscar_trenes(
    p_desde date,
    p_hasta date,
    p_origen text default null,
    p_destino text default null,
    p_tipo text default null,
    p_numero text default null
)
returns json
language plpgsql
stable
-- Un plan por combinación de filtros: con el genérico, sin filtros tarda un tercio más.
set plan_cache_mode = 'force_custom_plan'
-- `anon` tiene 3 segundos por consulta: un periodo largo en un equipo modesto puede necesitar más.
set statement_timeout = '15s'
as $$
begin
    return (
        with viajes as materialized (
            select distinct on (c.fecha, coalesce(c.principal, c.codigo_tren))
                   c.fecha, coalesce(c.principal, c.codigo_tren) as codigo_tren,
                   c.codigo_tren as numero, c.route_id,
                   subida.parada_id as subida, bajada.parada_id as bajada
            from public.circulaciones as c
            left join public.rutas as r using (route_id)
            cross join lateral (
                select h.parada_id, h.orden from public.horarios as h
                where h.codigo_tren = c.codigo_tren
                  and h.fecha = c.fecha
                  and (p_origen is null or h.parada_id = p_origen)
                order by h.orden
                limit 1
            ) as subida
            cross join lateral (
                select h.parada_id, h.orden from public.horarios as h
                where h.codigo_tren = c.codigo_tren
                  and h.fecha = c.fecha
                  and (p_destino is null or h.parada_id = p_destino)
                order by h.orden desc
                limit 1
            ) as bajada
            where c.fecha between p_desde and p_hasta
              -- El principal tiene todas las paradas de los demás: solo se miran por tipo o número.
              and (c.principal is null or p_tipo is not null or p_numero is not null)
              and (p_tipo is null or upper(r.tipo_servicio) = upper(p_tipo))
              -- El número comercial son las cinco primeras cifras del código; la sexta, la variante.
              and (
                  p_numero is null
                  or c.codigo_tren = p_numero
                  or left(c.codigo_tren, 5) = lpad(p_numero, 5, '0')
              )
              and subida.orden < bajada.orden
            order by c.fecha, coalesce(c.principal, c.codigo_tren), c.principal is null desc,
                     bajada.orden - subida.orden desc, c.codigo_tren
        ), trenes as materialized (
            select v.*, c.cancelado, desde.orden as orden_subida, hasta.orden as orden_bajada,
                   desde.salida, hasta.llegada,
                   case
                       when c.cancelado or not c.con_datos then null
                       -- Si aún no ha llegado, o no se le vio llegar, lo último que se supo de él.
                       else coalesce(hasta.delay_segundos, case when not exists (
                           select 1 from public.horarios as h
                           where h.codigo_tren = v.codigo_tren
                             and h.fecha = v.fecha
                             and h.orden > hasta.orden
                             and h.delay_segundos is not null
                       ) then c.delay_segundos end)
                   end as delay_segundos
            from viajes as v
            join public.circulaciones as c using (codigo_tren, fecha)
            join public.horarios as desde
                on desde.codigo_tren = v.codigo_tren
                and desde.fecha = v.fecha
                and desde.parada_id = v.subida
            join public.horarios as hasta
                on hasta.codigo_tren = v.codigo_tren
                and hasta.fecha = v.fecha
                and hasta.parada_id = v.bajada
            where c.con_datos
               or c.cancelado
               or num_nonnulls(p_origen, p_destino, p_tipo, p_numero) > 0
        ), tramos as (
            -- Sin distinguir el sentido: en el mapa es la misma vía.
            select least(a.parada_id, b.parada_id) as parada_a,
                   greatest(a.parada_id, b.parada_id) as parada_b,
                   count(*) as trenes,
                   avg(b.delay_segundos)::integer as delay_segundos
            from trenes as t
            join public.horarios as b
                on b.codigo_tren = t.codigo_tren
                and b.fecha = t.fecha
                and b.orden > t.orden_subida
                and b.orden <= t.orden_bajada
            join public.horarios as a
                on a.codigo_tren = b.codigo_tren and a.fecha = b.fecha and a.orden = b.orden - 1
            where b.delay_segundos is not null
            group by 1, 2
        )
        select json_build_object(
            'trenes', coalesce((
                select json_agg(json_build_object(
                    'codigo_tren', codigo_tren, 'fecha', fecha, 'numero', numero,
                    'route_id', route_id, 'subida', subida, 'bajada', bajada, 'salida', salida,
                    'llegada', llegada, 'delay_segundos', delay_segundos, 'cancelado', cancelado
                )) from trenes
            ), '[]'),
            'tramos', coalesce((select json_agg(tramos) from tramos), '[]')
        )
    );
end;
$$;

-- Paradas a las que se puede ir en un solo tren desde otra.
create function public.destinos_desde(p_origen text, p_desde date, p_hasta date)
returns text[]
language sql
stable
as $$
select coalesce(array_agg(distinct b.parada_id), '{}')
from public.horarios as a
join public.horarios as b
    on b.codigo_tren = a.codigo_tren and b.fecha = a.fecha and b.orden > a.orden
where a.parada_id = p_origen
  and a.fecha between p_desde and p_hasta;
$$;

-- ── Privilegios ──
revoke execute on function public.agrupar_numeros(date), public.calcular_retrasos(date)
from public, anon, authenticated;
grant execute on function public.agrupar_numeros(date), public.calcular_retrasos(date)
to service_role;

revoke execute on function
    public.buscar_trenes(date, date, text, text, text, text),
    public.destinos_desde(text, date, date)
from public;
grant execute on function
    public.buscar_trenes(date, date, text, text, text, text),
    public.destinos_desde(text, date, date)
to anon, authenticated, service_role;

-- ── Días ya guardados ──
analyze public.horarios;
select public.agrupar_numeros(fecha)
from (select distinct fecha from public.circulaciones) as dias;

-- Algunos trenes solo se vieron con un número que ahora es secundario: sus datos pasan al principal.
update public.circulaciones as p
set delay_segundos = s.delay_segundos,
    proxima_parada = s.proxima_parada
from public.circulaciones as s
where s.principal = p.codigo_tren
  and s.fecha = p.fecha
  and s.con_datos
  and not p.con_datos;

insert into public.observaciones (codigo_tren, fecha, capturado_en, parada_id, delay_segundos)
select p.codigo_tren, o.fecha, o.capturado_en, o.parada_id, o.delay_segundos
from public.observaciones as o
join public.circulaciones as s using (codigo_tren, fecha)
join public.circulaciones as p on p.codigo_tren = s.principal and p.fecha = s.fecha
where not p.con_datos
on conflict do nothing;

select public.calcular_retrasos(fecha)
from (select distinct fecha from public.observaciones) as dias;
