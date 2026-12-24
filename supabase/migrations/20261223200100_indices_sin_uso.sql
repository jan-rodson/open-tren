-- Ninguna consulta los usa: son de la primera web, que filtraba en la base por tipo, origen y destino.
-- El del retraso, además, obligaba a tocar todos los índices de la tabla en cada cambio.
drop index
    public.circulaciones_delay_idx,
    public.rutas_tipo_servicio_idx,
    public.rutas_origen_idx,
    public.rutas_destino_idx;
