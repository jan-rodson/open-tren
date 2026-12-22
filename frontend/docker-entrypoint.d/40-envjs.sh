#!/bin/sh
# Escribe /env.js con la configuración pública del contenedor. La imagen oficial de
# nginx ejecuta los scripts de este directorio en cada arranque, antes de levantar nginx.
set -e

: "${VITE_SUPABASE_PUBLISHABLE_KEY:?Falta la variable VITE_SUPABASE_PUBLISHABLE_KEY}"

cat > /usr/share/nginx/html/env.js <<ENVJS
window.__ENV__ = {
  VITE_SUPABASE_PUBLISHABLE_KEY: "${VITE_SUPABASE_PUBLISHABLE_KEY}",
};
ENVJS
