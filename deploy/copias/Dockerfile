# Copias de la base: pg_dump de la misma versión que el servidor y rclone para sacarlas fuera.
FROM alpine:3.23
RUN apk add --no-cache postgresql17-client rclone
COPY copiar.sh /usr/local/bin/copiar
RUN chmod +x /usr/local/bin/copiar
CMD ["sh", "-c", "while :; do copiar || echo 'La copia ha fallado: se reintenta en una hora' >&2; sleep 3600; done"]
