# TODO - Open Tren

## Corto plazo

- [ ] **Configurar dominio y TLS** para producción: cambiar puertos y URLs en
      `.env` (`SUPABASE_PUBLIC_URL`, `API_EXTERNAL_URL`, `SITE_URL`) y poner un
      proxy inverso delante.
- [ ] **Backup de la base**: incluir un procedimiento para `pg_dump` de los
      volúmenes (o del contenedor `db`) y probar una restauración.
- [ ] **Alertas de la ingesta**: avisar si una captura falla repetidamente o si
      la base deja de recibir actualizaciones.

## Mejoras de datos

- [ ] **Backfill histórico** de GTFS estático y retrasos para poblar el
      dashboard con más rango de fechas.
- [ ] **Validar respuestas con Pydantic** antes de procesar los JSON de Renfe
      (GTFS-RT y avisos) para detectar cambios de esquema.
- [ ] **Revisar valores anómalos de `delay_segundos`**: el feed de Renfe a
      veces publica retrasos muy negativos; decidir si se acotan o se marcan.
- [ ] **Limpieza de circulaciones antiguas**: política de retención para
      fechas pasadas (la ingesta carga ventanas futuras, pero la tabla crece).

## Frontend

- [ ] **Tests de componentes** adicionales en vitest (hoy hay uno básico).
- [ ] **Accesibilidad**: revisar contraste y navegación con teclado.
- [ ] **Resumen IA del PDF** (opcional): si se recupera, hacerlo en servidor
      con clave gestionada fuera del repo y sin exponerla al navegador.
