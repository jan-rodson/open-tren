-- Trenes que ya han debido salir cada día y de cuántos ha informado Renfe. Los días en los que la
-- ingesta estuvo parada no salen: sin esto parecerían días sin trenes o sin retrasos.
create function public.cobertura(p_desde date, p_hasta date)
returns table (fecha date, trenes integer, con_datos integer)
language sql
stable
as $$
select c.fecha, count(*)::integer, (count(*) filter (where c.con_datos))::integer
from public.circulaciones as c
where c.fecha between p_desde and p_hasta
  and c.principal is null
  and not c.cancelado
  and (c.fecha + c.hora_salida) at time zone 'Europe/Madrid' <= now()
group by c.fecha
order by c.fecha;
$$;

revoke execute on function public.cobertura(date, date) from public;
grant execute on function public.cobertura(date, date) to anon, authenticated, service_role;
