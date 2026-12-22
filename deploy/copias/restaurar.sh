#!/bin/sh
# Sustituye la base por una copia de /copias. Va en una sola transacción: si falla, queda como estaba.
set -eu

copia="/copias/$1"
sql=$(mktemp)
trap 'rm -f "$sql"' EXIT

# Se vacía entera antes: `pg_restore --clean` solo quita lo que hay en la copia, y falla si una
# migración posterior ha añadido algo.
echo 'drop schema if exists public, supabase_migrations cascade;' > "$sql"
pg_restore --file=- "$copia" >> "$sql"

pg_dump --format=custom --schema=public --schema=supabase_migrations \
    --file="/copias/antes-de-restaurar-$(date +%F-%H%M%S).dump"
# Hace falta el superusuario porque la copia incluye permisos que da la imagen de Supabase.
psql --username=supabase_admin --quiet --output=/dev/null --set=ON_ERROR_STOP=1 \
    --single-transaction --file="$sql"
vacuumdb --analyze-only --quiet --schema=public
echo "Restaurada $1"
