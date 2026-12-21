-- Open Tren: esquema base.
--
-- Es la única fuente de verdad del esquema. Se aplica con `python -m src.storage.migrations`
-- (el contenedor `migrate` lo hace solo al arrancar el compose).

-- ── Rutas: una por route_id del GTFS estático ──
create table public.rutas (
    route_id       text primary key,
    tipo_servicio  text not null default '',
    origen_nombre  text not null default '',
    destino_nombre text not null default '',
    updated_at     timestamp with time zone not null default now()
);

-- ── Circulaciones: un viaje por trip_id ──
create table public.circulaciones (
    trip_id        text primary key,
    codigo_tren    text not null,
    fecha          date not null,
    route_id       text references public.rutas (route_id) on delete set null,
    hora_salida    time not null,
    hora_llegada   time not null,
    delay_segundos integer not null default 0,
    updated_at     timestamp with time zone not null default now()
);

-- ── updated_at automático ──
create function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

revoke execute on function public.set_updated_at() from public, anon, authenticated;

create trigger rutas_set_updated_at
    before update on public.rutas
    for each row execute function public.set_updated_at();

create trigger circulaciones_set_updated_at
    before update on public.circulaciones
    for each row execute function public.set_updated_at();

-- ── Actualización masiva de retrasos ──
-- Solo toca viajes que ya existen: un trip desconocido nunca crea una fila vacía,
-- y no reescribe filas cuyo retraso no ha cambiado.
create function public.actualizar_delays(p_actualizaciones jsonb)
returns integer
language sql
as $$
with datos as (
    select *
    from jsonb_to_recordset(p_actualizaciones) as x (trip_id text, delay_segundos integer)
), actualizados as (
    update public.circulaciones as c
    set delay_segundos = d.delay_segundos
    from datos as d
    where c.trip_id = d.trip_id
      and c.delay_segundos is distinct from d.delay_segundos
    returning 1
)
select count(*)::integer from actualizados;
$$;

revoke execute on function public.actualizar_delays(jsonb) from public, anon, authenticated;
grant execute on function public.actualizar_delays(jsonb) to service_role;

-- ── Índices ──
create index circulaciones_fecha_idx on public.circulaciones (fecha);
create index circulaciones_route_id_idx on public.circulaciones (route_id);
create index circulaciones_delay_idx on public.circulaciones (delay_segundos)
    where delay_segundos > 120;
create index rutas_origen_idx on public.rutas (origen_nombre);
create index rutas_destino_idx on public.rutas (destino_nombre);
create index rutas_tipo_servicio_idx on public.rutas (tipo_servicio);

-- ── Seguridad ──
-- El dashboard no tiene login: lectura pública y escritura solo con service_role.
alter table public.rutas enable row level security;
alter table public.circulaciones enable row level security;

create policy "lectura publica rutas" on public.rutas
    for select to anon, authenticated using (true);

create policy "lectura publica circulaciones" on public.circulaciones
    for select to anon, authenticated using (true);
