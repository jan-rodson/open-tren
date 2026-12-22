-- Qué trenes tienen datos y retraso medio de cada tramo de la red.

-- ── Trenes con datos ──
-- Renfe no informa de todos los viajes del GTFS: unos son el mismo tren con otro número comercial y
-- otros van por carretera. Sin esta marca, su retraso 0 parecería puntualidad.
alter table public.circulaciones add column con_datos boolean not null default false;

update public.circulaciones as c
set con_datos = true
where exists (
    select 1 from public.observaciones as o
    where o.codigo_tren = c.codigo_tren and o.fecha = c.fecha
);

create function public.marcar_con_datos()
returns trigger
language plpgsql
as $$
begin
    update public.circulaciones as c
    set con_datos = true
    from nuevas as n
    where c.codigo_tren = n.codigo_tren
      and c.fecha = n.fecha
      and not c.con_datos;
    return null;
end;
$$;

create trigger observaciones_marcar_con_datos
after insert on public.observaciones
referencing new table as nuevas
for each statement execute function public.marcar_con_datos();

-- ── Retraso por tramo ──
-- Resumen por día y ruta. Calcularlo desde `observaciones` en cada visita tardaría segundos.
create table public.retrasos_tramo (
    fecha          date not null,
    route_id       text not null references public.rutas (route_id) on delete cascade,
    -- Paradas consecutivas, en el sentido de la marcha.
    desde          text not null references public.paradas (parada_id),
    hasta          text not null references public.paradas (parada_id),
    trenes         integer not null,
    -- Suma de los retrasos al llegar a `hasta`: así se pueden promediar varios días.
    delay_segundos bigint not null,
    primary key (fecha, route_id, desde, hasta)
);

alter table public.retrasos_tramo enable row level security;
create policy "lectura publica retrasos_tramo" on public.retrasos_tramo
    for select to anon, authenticated using (true);
revoke all on public.retrasos_tramo from anon, authenticated;
grant select on public.retrasos_tramo to anon, authenticated;
grant select, insert, update, delete on public.retrasos_tramo to service_role;

-- Rehace el resumen de un día. El retraso de una parada es el de su última observación; si se pasó
-- sin observar, se interpola entre las dos observadas más cercanas.
create function public.resumir_tramos(p_fecha date)
returns integer
language plpgsql
as $$
declare
    v_tramos integer;
begin
    -- La ingesta y una importación pueden rehacer el mismo día a la vez.
    perform pg_advisory_xact_lock(hashtext('resumir_tramos'), p_fecha - date '2000-01-01');
    delete from public.retrasos_tramo where fecha = p_fecha;

    insert into public.retrasos_tramo (fecha, route_id, desde, hasta, trenes, delay_segundos)
    with ultimas as (
        select distinct on (codigo_tren, parada_id) codigo_tren, parada_id, delay_segundos
        from public.observaciones
        where fecha = p_fecha and parada_id is not null
        order by codigo_tren, parada_id, capturado_en desc
    ), pasos as (
        select c.codigo_tren, c.route_id, h.orden, h.parada_id, u.delay_segundos,
               lag(h.parada_id) over por_tren as anterior,
               -- Numeran los huecos: comparten número las paradas con la misma observada al lado.
               count(u.delay_segundos) over por_tren as hueco_antes,
               count(u.delay_segundos) over (
                   partition by c.codigo_tren order by h.orden desc
               ) as hueco_despues
        from public.circulaciones as c
        join public.horarios as h using (codigo_tren, fecha)
        left join ultimas as u using (codigo_tren, parada_id)
        where c.fecha = p_fecha
          and c.con_datos
          and not c.cancelado
          and c.route_id is not null
        window por_tren as (partition by c.codigo_tren order by h.orden)
    ), extremos as (
        select route_id, anterior, parada_id, orden,
               max(delay_segundos) over antes as delay_antes,
               max(orden) filter (where delay_segundos is not null) over antes as orden_antes,
               max(delay_segundos) over despues as delay_despues,
               max(orden) filter (where delay_segundos is not null) over despues as orden_despues
        from pasos
        where hueco_antes > 0 and hueco_despues > 0
        window antes as (partition by codigo_tren, hueco_antes),
               despues as (partition by codigo_tren, hueco_despues)
    )
    select p_fecha, route_id, anterior, parada_id, count(*),
           sum(
               delay_antes + coalesce(
                   (delay_despues - delay_antes) * (orden - orden_antes)
                       / nullif(orden_despues - orden_antes, 0),
                   0
               )
           )
    from extremos
    where anterior is not null
    group by route_id, anterior, parada_id;

    get diagnostics v_tramos = row_count;
    return v_tramos;
end;
$$;

-- Retraso medio de cada tramo en un periodo, sin distinguir el sentido, para pintarlo en el mapa.
create function public.retraso_por_tramo(
    p_desde date,
    p_hasta date,
    p_origen text default null,
    p_destino text default null,
    p_tipo text default null
)
returns table (parada_a text, parada_b text, trenes integer, delay_segundos integer)
language sql
stable
as $$
select least(t.desde, t.hasta),
       greatest(t.desde, t.hasta),
       sum(t.trenes)::integer,
       (sum(t.delay_segundos) / sum(t.trenes))::integer
from public.retrasos_tramo as t
join public.rutas as r using (route_id)
where t.fecha between p_desde and p_hasta
  and (p_origen is null or r.origen_nombre = p_origen)
  and (p_destino is null or r.destino_nombre = p_destino)
  and (p_tipo is null or r.tipo_servicio = p_tipo)
group by 1, 2;
$$;

revoke execute on function public.marcar_con_datos(), public.resumir_tramos(date)
from public, anon, authenticated;
grant execute on function public.resumir_tramos(date) to service_role;
revoke execute on function public.retraso_por_tramo(date, date, text, text, text) from public;
grant execute on function public.retraso_por_tramo(date, date, text, text, text)
to anon, authenticated, service_role;

select public.resumir_tramos(fecha)
from (select distinct fecha from public.observaciones) as dias;
