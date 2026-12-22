#!/bin/sh
# Copia de la base. Se ejecuta cada hora: la copia se hace una vez al día y las demás veces solo se
# asegura de que ha llegado a COPIAS_DESTINO, así que un fallo de red se arregla solo.
set -eu

hoy="/copias/open-tren-$(date +%F).dump"

hay_datos=$(psql -Atc 'select exists (select from public.circulaciones)')
if [ "$hay_datos" != t ]; then
    echo "La base está vacía: no hay nada que copiar"
    exit 0
fi

if [ ! -e "$hoy" ]; then
    pg_dump --format=custom --schema=public --schema=supabase_migrations --file="$hoy.parcial"
    # Leerla entera detecta una copia cortada; solo entonces cuenta como la de hoy.
    pg_restore --file=/dev/null "$hoy.parcial"
    mv "$hoy.parcial" "$hoy"
    echo "Copia guardada: $hoy"
    find /copias -name 'open-tren-*.dump' -mtime +7 -delete
fi

if [ -n "${COPIAS_DESTINO:-}" ]; then
    # Nunca pisa ni borra una copia externa reciente, aunque la carpeta local esté mal o vacía.
    rclone copy /copias "$COPIAS_DESTINO" --include 'open-tren-*.dump' --ignore-existing
    rclone delete "$COPIAS_DESTINO" --include 'open-tren-*.dump' --min-age 30d
fi

if [ -n "${PING_COPIAS_URL:-}" ]; then
    wget -q -T 10 -O /dev/null "$PING_COPIAS_URL"
fi
