-- Retrasos de viajes que desaparecen del feed y privilegios mínimos de lectura.

-- ── Viajes que desaparecen del GTFS-RT ──
-- Renfe solo publica trenes con retraso: uno que recupera la puntualidad deja de aparecer
-- y conservaría su último retraso para siempre. Pero también desaparecen los que terminan,
-- y en esos el último retraso es el resultado final. Los distingue la llegada programada:
--   · ausente ANTES de su llegada programada: ha recuperado el tiempo (o ha llegado antes
--     de hora), así que su retraso pasa a 0;
--   · ausente DESPUÉS: puede haber terminado con retraso, así que se conserva.
create function public.reiniciar_delays_ausentes(p_presentes text[], p_ahora timestamptz)
returns integer
language sql
as $$
with reiniciados as (
    update public.circulaciones as c
    set delay_segundos = 0
    where c.delay_segundos > 0
      and c.fecha >= (p_ahora at time zone 'Europe/Madrid')::date - 1
      -- Si llega a una hora menor que la de salida, llega al día siguiente.
      and c.fecha + c.hora_llegada
          + case when c.hora_llegada < c.hora_salida then interval '1 day' else interval '0' end
          > p_ahora at time zone 'Europe/Madrid'
      and not exists (
          select 1 from unnest(p_presentes) as p (trip_id) where p.trip_id = c.trip_id
      )
    returning 1
)
select count(*)::integer from reiniciados;
$$;

revoke execute on function public.reiniciar_delays_ausentes(text[], timestamptz)
    from public, anon, authenticated;
grant execute on function public.reiniciar_delays_ausentes(text[], timestamptz) to service_role;

-- ── Privilegios ──
-- Supabase concede todos los privilegios de tabla a anon y authenticated. RLS frena INSERT,
-- UPDATE y DELETE, pero no TRUNCATE: se deja solo la lectura, también en tablas futuras.
revoke all on public.rutas, public.circulaciones from anon, authenticated;
grant select on public.rutas, public.circulaciones to anon, authenticated;

alter default privileges in schema public
    revoke insert, update, delete, truncate, references, trigger on tables
    from anon, authenticated;
