-- Permite aplicar capturas antiguas sin pisar datos más recientes: se usa para importar el
-- histórico y para rellenar los huecos en los que la ingesta estuvo parada.

-- Cambios respecto a la versión anterior:
-- - Una captura no modifica la circulación si ya hay una observación posterior de ese tren; solo
--   añade su observación al histórico, comparada con la inmediatamente anterior.
-- - Si el feed no dice la próxima parada (hasta marzo de 2026 no lo hacía), se deduce del horario:
--   es la primera a la que, con su retraso, el tren aún no ha llegado.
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
), elegidos as (
    select distinct on (codigo_tren, fecha) *
    from con_fecha
    where fecha is not null
    order by codigo_tren, fecha,
             (not cancelado and proxima_parada is not null) desc, cancelado desc, posicion desc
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

-- Igual que antes, pero ignora los trenes con observaciones posteriores a la captura y los de días
-- que en ese momento aún no habían llegado.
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
          select 1 from public.observaciones as o
          where o.codigo_tren = c.codigo_tren
            and o.fecha = c.fecha
            and o.capturado_en > p_ahora
      )
    returning c.delay_segundos
)
select count(*) filter (where delay_segundos = 0)::integer from ausentes;
$$;
