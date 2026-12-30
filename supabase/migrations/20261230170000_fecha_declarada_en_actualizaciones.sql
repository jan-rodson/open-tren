-- Renfe puede enviar cancelaciones del mismo tren para varias fechas en una captura.
-- Si trae la fecha, ya no hace falta buscarla en los horarios. Se sigue protegiendo al tren que
-- ya pasó por su origen, como hace servicio_cancelado para las capturas sin fecha.
create or replace function public.actualizar_delays(p_actualizaciones jsonb, p_ahora timestamptz)
returns integer
language sql
as $$
with datos as (
    select codigo_tren,
           fecha as fecha_declarada,
           coalesce(cancelado, false) as cancelado,
           case when cancelado then 0 else delay_segundos end as delay_segundos,
           proxima_parada,
           posicion
    from rows from (
        jsonb_to_recordset(p_actualizaciones) as (
            codigo_tren text, fecha date, delay_segundos integer, cancelado boolean,
            proxima_parada text
        )
    ) with ordinality
        as x (codigo_tren, fecha, delay_segundos, cancelado, proxima_parada, posicion)
), con_fecha as (
    select d.*,
           case when d.fecha_declarada is not null then d.fecha_declarada
                when d.cancelado then public.servicio_cancelado(d.codigo_tren, p_ahora)
                else public.servicio_en_curso(d.codigo_tren, d.delay_segundos, p_ahora)
           end as fecha
    from datos as d
), con_tren as (
    select coalesce(c.principal, f.codigo_tren) as codigo_tren, f.fecha, f.cancelado,
           f.delay_segundos, f.proxima_parada, f.posicion, c.principal is null as propio
    from con_fecha as f
    join public.circulaciones as c using (codigo_tren, fecha)
    where not f.cancelado
       or (c.principal is null and (
           f.fecha_declarada is null
           or c.proxima_parada is null
           or c.proxima_parada = (
               select h.parada_id from public.horarios as h
               where h.codigo_tren = c.codigo_tren and h.fecha = c.fecha
               order by h.orden
               limit 1
           )
       ))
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
        proxima_parada = s.proxima_parada
    from servicios as s
    where c.codigo_tren = s.codigo_tren
      and c.fecha = s.fecha
      and not s.superado
      and (c.delay_segundos, c.cancelado, c.proxima_parada)
          is distinct from (s.delay_segundos, s.cancelado, s.proxima_parada)
    returning 1
)
select count(*)::integer from actualizados;
$$;

revoke execute on function public.actualizar_delays(jsonb, timestamptz)
    from public, anon, authenticated;
