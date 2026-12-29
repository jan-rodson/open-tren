# Base de datos para Railway, que no admite montar archivos ni más de un volumen por servicio. En
# local y en un servidor propio, compose.yaml usa la imagen de Supabase sin construir nada.
FROM supabase/postgres:17.12.0.010

COPY volumes/db/roles.sql /docker-entrypoint-initdb.d/init-scripts/99-roles.sql

# La raíz del volumen no está vacía (lost+found) y PostgreSQL no la acepta como carpeta de datos.
ENV PGDATA=/var/lib/postgresql/data/pgdata

# Como en compose.yaml, y con el WAL acotado: por defecto puede llegar a 1 GB, más que el volumen.
CMD ["postgres", "-c", "config_file=/etc/postgresql/postgresql.conf", \
     "-c", "data_directory=/var/lib/postgresql/data/pgdata", "-c", "log_statement=none", \
     "-c", "shared_buffers=32MB", "-c", "shared_preload_libraries=", \
     "-c", "max_wal_size=96MB", "-c", "min_wal_size=32MB"]
