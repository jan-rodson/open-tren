# Pendiente

## Siguiente

- [ ] **Dominio propio** para la web, que ya corre en Railway ([`docs/railway.md`](docs/railway.md)). Entonces
      `/rest/v1/` podrá decir su dirección (`PGRST_OPENAPI_SERVER_PROXY_URI`) en lugar de `0.0.0.0:3000`. Para
      gastar menos ya no hace falta Cloudflare (ADR-027); si se pone delante, la IP del visitante llegará por otra
      cabecera: revisar `nginx.conf`.

## Datos

- [ ] **Comparar con Renfe**, en una página aparte y mes a mes. Sus cifras salen mejores con el mismo límite
      (ADR-026): cuando publique las de diciembre, ver si recogiendo cada minuto se acercan. Solo las da en los
      gráficos de su [informe](https://grupo.renfe.com/es/es/gobierno-y-transparencia/puntualidad-en-los-servicios):
      hay que copiarlas a mano, una vez al mes.
- [ ] **Iryo y Ouigo**: no publican sus retrasos. El Reglamento (UE) 2024/490 fija el 1 de diciembre de 2025 para
      que los datos en directo estén en el Punto de Acceso Nacional: preguntar al Ministerio de Transportes.
- [ ] **Retención**: la base crece unos 3 MB por día de servicio (1 GB al año). No urge.

Faltan capturas del 14 de marzo al 20 de diciembre de 2026. Renfe Data no ofrece un histórico descargable de
los retrasos anunciados. El 29 de diciembre dejó de incluir el retraso en las actualizaciones de viaje y ese
día tiene cobertura parcial.

## Web

- [ ] **Accesibilidad**: revisar la navegación con teclado y con lector de pantalla.
- [ ] **Firefox y Safari**: solo se ha probado en Chromium.
