# Pendiente

## Siguiente

- [ ] **Dominio propio** para la web, que ya corre en Railway ([`docs/railway.md`](docs/railway.md)), con
      Cloudflare delante. Entonces la IP del visitante llega por otra cabecera: revisar `nginx.conf`. Y
      `/rest/v1/` podrá decir su dirección (`PGRST_OPENAPI_SERVER_PROXY_URI`) en lugar de `0.0.0.0:3000`.

## Datos

- [ ] **Adelantos imposibles**: el feed trae a veces retrasos muy negativos. De los 20.450 trenes medidos hasta el
      22 de diciembre de 2026, 38 salen con más de 10 minutos de adelanto y, de ellos, 14 con más de 20 (hasta 9
      horas). Cuentan en las medias, que bajan dos décimas. Decidir si se descartan.
- [ ] **Trenes que desaparecen**: si un tren retrasado falta 10 minutos en el feed antes de su hora de
      llegada, su retraso pasa a 0 (ADR-010 y ADR-012). En febrero y marzo le pasó a uno de cada 20 y, de los
      que luego volvieron, solo la mitad lo hizo en hora. Decidir si es mejor conservar su último retraso:
      los trenes con retraso pasarían del 74 % al 78 %.
- [ ] **Comparar con Renfe**: sus cifras de puntualidad salen mejores
      ([metodología](frontend/public/metodologia.md#comparación-con-las-cifras-de-renfe)). Cuando publique las
      de diciembre, ver si recogiendo cada minuto se acercan.
- [ ] **Retención**: la base crece unos 3 MB por día de servicio (1 GB al año). No urge.

No hay datos del 14 de marzo al 20 de diciembre de 2026: nadie los capturó y Renfe no publica histórico.

## Web

- [ ] **Accesibilidad**: revisar la navegación con teclado y con lector de pantalla.
- [ ] **Firefox y Safari**: solo se ha probado en Chromium.
