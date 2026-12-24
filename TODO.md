# Pendiente

## Siguiente

- [ ] **Dominio propio** para la web, que ya corre en Railway ([`docs/railway.md`](docs/railway.md)), con
      Cloudflare delante. Entonces la IP del visitante llega por otra cabecera: revisar `nginx.conf`.

## Datos

- [ ] **Adelantos imposibles**: el feed trae a veces retrasos muy negativos. De 21.251 trenes medidos hasta el
      23 de diciembre de 2026, 45 salen con más de 10 minutos de adelanto y 14 con más de una hora (hasta 9
      horas), y cuentan en las medias. Decidir si se descartan.
- [ ] **Retención**: la base crece unos 3 MB por día de servicio (1 GB al año). No urge.

No hay datos del 14 de marzo al 20 de diciembre de 2026: nadie los capturó y Renfe no publica histórico.

## Web

- [ ] **Accesibilidad**: revisar contraste y navegación con teclado.
- [ ] **Firefox y Safari**: solo se ha probado en Chromium.
