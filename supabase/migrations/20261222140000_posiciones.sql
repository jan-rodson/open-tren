-- Posición en vivo de los trenes.

create table public.posiciones (
    vehiculo_id  text primary key,
    codigo_tren  text not null,
    -- null si el tren no está en el GTFS (servicios añadidos). La clave ajena no se comprueba.
    fecha        date,
    latitud      double precision not null,
    longitud     double precision not null,
    estado       text,
    parada_id    text,
    capturado_en timestamp with time zone not null,
    foreign key (codigo_tren, fecha)
        references public.circulaciones (codigo_tren, fecha) on delete cascade
);

create index posiciones_circulacion_idx on public.posiciones (codigo_tren, fecha);

alter table public.posiciones enable row level security;
create policy "lectura publica posiciones" on public.posiciones
    for select to anon, authenticated using (true);

-- Sustituye las posiciones por las de la última captura.
-- El feed repite cada vehículo por cada variante del viaje que hace (Madrid-Irún, Madrid-Burgos…):
-- se queda la que está en el GTFS, dice a qué parada va y tiene el recorrido más largo.
create function public.actualizar_posiciones(p_posiciones jsonb, p_ahora timestamptz)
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
           x.vehiculo_id, x.codigo_tren, s.fecha, x.latitud, x.longitud, x.estado, x.parada_id,
           p_ahora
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

revoke execute on function public.actualizar_posiciones(jsonb, timestamptz)
    from public, anon, authenticated;
grant execute on function public.actualizar_posiciones(jsonb, timestamptz) to service_role;
