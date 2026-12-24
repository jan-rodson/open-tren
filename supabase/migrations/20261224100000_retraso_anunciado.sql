-- El retraso de un tren es el último que anunció Renfe, sin suposiciones (ADR-026).

-- Un tren retrasado que faltaba 10 minutos en el feed pasaba a 0, como si se hubiera recuperado. Pero
-- los puntuales desaparecen del feed con la misma antelación que los demás: faltar no dice nada.
drop function public.reiniciar_delays_ausentes(text[], timestamptz);

-- Igual que antes, pero sin apuntar las ausencias.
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

alter table public.circulaciones drop column ausente_desde;

-- Igual que antes, pero rehace también el retraso de cada tren, el de su última observación. Al capturar
-- ya queda puesto; hace falta al cargar un día publicado, que se calculó con las reglas de entonces.
-- Y lo que estima va en minutos enteros, como lo que da Renfe.
create or replace function public.calcular_retrasos(p_fecha date)
returns integer
language plpgsql
as $$
declare
    v_total integer;
begin
    -- La ingesta y una importación pueden rehacer el mismo día a la vez.
    perform pg_advisory_xact_lock(hashtext('calcular_retrasos'), p_fecha - date '2000-01-01');

    with ultimas as (
        select distinct on (codigo_tren) codigo_tren, delay_segundos
        from public.observaciones
        where fecha = p_fecha
        order by codigo_tren, capturado_en desc
    )
    update public.circulaciones as c
    set delay_segundos = coalesce(u.delay_segundos, 0),
        con_datos = u.codigo_tren is not null
    from public.circulaciones as antes
    left join ultimas as u using (codigo_tren)
    where antes.fecha = p_fecha
      and not antes.cancelado
      and c.codigo_tren = antes.codigo_tren
      and c.fecha = antes.fecha
      and (c.delay_segundos, c.con_datos)
          is distinct from (coalesce(u.delay_segundos, 0), u.codigo_tren is not null);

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
               60 * round((
                   delay_antes + (delay_despues - delay_antes)::numeric * (orden - orden_antes)
                       / greatest(orden_despues - orden_antes, 1)
               ) / 60)::integer as delay_segundos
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

-- ── Días ya guardados ──
-- Un adelanto de media hora o más es un fallo de Renfe. Ya no se recogen.
delete from public.observaciones where delay_segundos <= -1800;

select public.calcular_retrasos(fecha)
from (select distinct fecha from public.circulaciones where con_datos) as dias;
