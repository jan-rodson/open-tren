-- PostgREST entra en la base con el rol `authenticator`, que la imagen crea sin contraseña.
\set pgpass `echo "$POSTGRES_PASSWORD"`

ALTER USER authenticator WITH PASSWORD :'pgpass';
