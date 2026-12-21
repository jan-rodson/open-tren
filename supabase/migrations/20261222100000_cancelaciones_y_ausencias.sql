-- Cancelaciones como estado propio y reinicio de ausentes tras dos capturas seguidas.

alter table public.circulaciones
    -- Un tren cancelado no es puntual ni llega tarde: no cuenta en las métricas de puntualidad.
    add column cancelado boolean not null default false,
    -- Primera captura en la que faltó del feed antes de llegar; null si no está pendiente.
    add column ausente_desde timestamp with time zone;

-- ── Actualización de los viajes presentes en el feed ──
-- Solo toca viajes que ya existen y filas que cambian. Reaparecer anula la ausencia pendiente.
create or replace function public.actualizar_delays(p_actualizaciones jsonb)
returns integer
language sql
as $$
with datos as (
    select trip_id,
           coalesce(cancelado, false) as cancelado,
           case when cancelado then 0 else delay_segundos end as delay_segundos
    from jsonb_to_recordset(p_actualizaciones)
        as x (trip_id text, delay_segundos integer, cancelado boolean)
), actualizados as (
    update public.circulaciones as c
    set delay_segundos = d.delay_segundos,
        cancelado = d.cancelado,
        ausente_desde = null
    from datos as d
    where c.trip_id = d.trip_id
      and (c.delay_segundos, c.cancelado, c.ausente_desde)
          is distinct from (d.delay_segundos, d.cancelado, null::timestamptz)
    returning 1
)
select count(*)::integer from actualizados;
$$;

-- ── Viajes que desaparecen del GTFS-RT ──
-- Un feed incompleto también hace desaparecer trenes que siguen con retraso, así que una sola
-- ausencia no basta:
--   · la primera, antes de la llegada programada, solo se anota en `ausente_desde`;
--   · la segunda seguida pone el retraso a 0, aunque la llegada ya haya pasado: lo que indica
--     que se recuperó es que la primera ocurriera antes de llegar.
-- Quien falta por primera vez después de su llegada programada ha podido terminar con retraso
-- y lo conserva. Una cancelación no se deshace por desaparecer del feed.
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
          c.ausente_desde < p_ahora
          or (
              c.ausente_desde is null
              -- Si llega a una hora menor que la de salida, llega al día siguiente.
              and c.fecha + c.hora_llegada
                  + case when c.hora_llegada < c.hora_salida
                         then interval '1 day' else interval '0' end
                  > p_ahora at time zone 'Europe/Madrid'
          )
      )
      and not exists (
          select 1 from unnest(p_presentes) as p (trip_id) where p.trip_id = c.trip_id
      )
    returning c.delay_segundos
)
select count(*) filter (where delay_segundos = 0)::integer from ausentes;
$$;
