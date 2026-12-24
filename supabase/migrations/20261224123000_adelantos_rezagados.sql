-- Mientras se desplegaba 20261224100000, la recogida antigua hizo una captura más y volvió a apuntar dos
-- adelantos imposibles. La nueva ya no los recoge (ADR-026).
delete from public.observaciones where delay_segundos <= -1800;

select public.calcular_retrasos(date '2026-12-24');
