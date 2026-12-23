# TODO - Open Tren

## Siguiente

- [ ] **Publicar la web** en Railway, donde ya corre la recogida ([`docs/railway.md`](docs/railway.md)):
      dominio, servidor MCP y límites por visitante detrás de su proxy.
- [ ] **Copias fuera de Railway** y aviso si la ingesta se para (`PING_INGESTA_URL`).

## Datos

- [ ] **Adelantos imposibles**: el feed trae a veces retrasos muy negativos. El 23 de diciembre había
      45 trenes con más de 10 minutos de adelanto y 13 con más de una hora (hasta 9 horas), y cuentan
      en las medias. Decidir si se descartan.
- [ ] **Retención**: la base crece unos 3 MB por día de servicio (1 GB al año). No urge.

No hay datos del 14 de marzo al 20 de diciembre de 2026: nadie los capturó y Renfe no publica
histórico.

## Frontend

- [ ] **Accesibilidad**: revisar contraste y navegación con teclado.
- [ ] **Firefox y Safari**: solo se ha probado en Chromium.
