# Colaborar en Open Tren

Para probar el proyecto no hace falta pedir acceso ni claves: todo corre en tu equipo, con su propia base
de datos, y nada de lo que hagas llega a la web pública.

## Probarlo

Requisitos: Docker con Compose v2 y Python 3.

```bash
git clone https://github.com/jan-rodson/open-tren && cd open-tren
make gen-env   # crea .env, con la contraseña de tu base
make up        # levanta todo en http://localhost:8080
make historico # opcional: los días anteriores
```

Al arrancar, la ingesta descarga de Renfe los trenes de hoy y de los próximos días, y sus retrasos desde ese
momento. `make historico` añade los días publicados en las
[releases](https://github.com/jan-rodson/open-tren/releases), para ver la web con contenido sin esperar.

`make down` lo para y `make reset-db` borra también los datos.

## Hacer un cambio

1. Crea una rama y haz el cambio. Las normas están en [`docs/steering/`](docs/steering/), y el código, los
   comentarios y los commits van en español.
2. Pruébalo con `make up`. Para trabajar solo en la web, con recarga automática, sigue
   [Desarrollo local](README.md#desarrollo-local).
3. Pasa `make install` una vez y `make check` antes de subirlo. Necesitas
   [uv](https://docs.astral.sh/uv/) y Node.js.
4. Abre el PR. GitHub repite las pruebas y además levanta el proyecto entero, en cuanto alguien del proyecto
   lo aprueba.

## Revisar el PR de otra persona

```bash
make copia                 # si tu base tiene datos que quieres conservar: el PR puede cambiarla
gh pr checkout <número>
make up
```

Lee antes los cambios: `make up` ejecuta ese código en tu equipo.

## Avisar de un fallo de seguridad

No abras una incidencia pública: usa
[este formulario privado](https://github.com/jan-rodson/open-tren/security/advisories/new).
