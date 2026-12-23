# Publicar Open Tren en un servidor

Guía para tener la web en internet, con HTTPS, copias y avisos. Todo lo que aquí se levanta es el
mismo `compose.yaml` que en local; lo que cambia son dos líneas del `.env`.

La recogida de datos del proyecto no usa esta guía: está en Railway ([`railway.md`](railway.md)).

## 1. Servidor

Basta un VPS con Debian o Ubuntu LTS, 2 GB de memoria y 20 GB de disco. El stack usa unos 400 MB
de memoria y la base crece unos 2 MB por día de servicio.

- Entra por SSH **con clave** y desactiva las contraseñas: `PasswordAuthentication no` en
  `/etc/ssh/sshd_config.d/00-claves.conf` y `sudo systemctl reload ssh`. Comprueba desde otra
  terminal que puedes entrar antes de cerrar la que tienes abierta.
- Actualizaciones de seguridad automáticas: `sudo apt install unattended-upgrades`.
- [Instala Docker](https://docs.docker.com/engine/install/) desde su repositorio oficial, y `git`
  y `make` con `apt`.
- Si el proveedor tiene cortafuegos, abre solo 22, 80 y 443. Los puertos que Docker publica se
  saltan `ufw`; por eso el stack publica el resto solo en `127.0.0.1`.

## 2. Dominio

Crea un registro `A` que apunte a la IPv4 del servidor. **No crees un registro `AAAA`**: con la red
por defecto de Docker, todos los visitantes IPv6 parecerían el mismo y compartirían el límite de
peticiones.

## 3. Arrancar

```bash
git clone https://github.com/jan-rodson/open-tren.git && cd open-tren
make gen-env          # crea .env con contraseñas y claves propias de este servidor
nano .env             # COMPOSE_PROFILES=produccion y DOMINIO=tudominio.es
make up
```

Caddy pide el certificado la primera vez que arranca, así que el dominio ya tiene que apuntar al
servidor. Si no lo consigue, el motivo está en `docker compose logs caddy`.

## 4. Traer los datos que ya tienes

En el equipo de origen, `make copia` deja la base en `./copias/open-tren-<fecha>.dump`. Súbela y
restáurala:

```bash
scp copias/open-tren-<fecha>.dump usuario@servidor:open-tren/copias/origen.dump   # en el origen
make restaurar COPIA=copias/origen.dump                                           # en el servidor
```

Se restaura en una sola transacción: si algo falla, la base queda como estaba. Antes guarda la
actual en `copias/antes-de-restaurar-<fecha>.dump`, que puedes borrar cuando compruebes que todo
está bien. Los ficheros en crudo del volumen `ingest-data` (avisos y copias del feed) no van en ella.

## 5. Copias fuera del servidor

El contenedor `copias` guarda una copia al día en `./copias` y conserva las de una semana. Eso no
protege de perder el servidor. Para guardarlas también fuera, 30 días, sirve cualquier
[proveedor compatible con rclone](https://rclone.org/overview/):

```bash
docker compose run --rm copias rclone config     # crea un remoto, por ejemplo «externo»
nano .env                                        # COPIAS_DESTINO=externo:open-tren
make up && make copia                            # la primera sube en el momento
```

Configúralo **después** del paso 4, para que la primera copia externa ya lleve los datos, y no uses
el mismo destino en dos equipos: solo se guarda la primera copia de cada día.

Para recuperarla en un servidor nuevo, configura el mismo remoto y:

```bash
docker compose exec copias rclone copy externo:open-tren/open-tren-<fecha>.dump /copias
make restaurar COPIA=copias/open-tren-<fecha>.dump
```

## 6. Enterarte si algo se para

Un aviso que sale del propio servidor no llega si el servidor se cae. Por eso es al revés: el stack
llama a un servicio externo mientras todo va bien, y ese servicio te avisa cuando deja de recibir
llamadas. Con [healthchecks.io](https://healthchecks.io) o similar:

| Comprobación | Variable en `.env` | Cada cuánto llama | Avisar tras |
| --- | --- | --- | --- |
| Ingesta | `PING_INGESTA_URL` | 1 minuto | 15 minutos |
| Copias | `PING_COPIAS_URL` | 1 hora | 3 horas |

Para la web, crea en un servicio que vigile direcciones una comprobación de
`https://tudominio.es/rest/v1/rutas?limit=1`: pasa por Caddy, nginx, la API y la base.

## 7. Mantenerlo

- **Actualizar:** `make desplegar` trae `main` y levanta lo que haya cambiado. Dependabot abre cada
  semana los PR con versiones nuevas; se fusionan si la CI, que levanta el stack entero, está en verde.
- **Volver atrás:** `git switch --detach <commit> && make up`. Las migraciones no se deshacen: si el
  cambio tocaba la base, restaura además la copia de antes. Para seguir, `git switch main`.
- **Sistema:** `sudo apt update && sudo apt upgrade` de vez en cuando, que incluye Docker.
- **Consultar la base:** `make psql`. No hay panel web de administración, a propósito.
- **PostgreSQL mayor (17 → 18):** no basta con cambiar la etiqueta. Haz `make copia`, crea la base
  nueva y restaura.
- **Espacio:** `docker image prune` borra las imágenes de versiones anteriores.
