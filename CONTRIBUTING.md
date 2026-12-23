# Colaborar en Open Tren

Para probar el proyecto no hace falta pedir acceso ni claves: todo corre en tu equipo, con su propia base
de datos, y nada de lo que hagas llega a la web pública.

## Probarlo

Requisitos: Docker con Compose v2 y Python 3.

```bash
git clone https://github.com/jan-rodson/open-tren && cd open-tren
make gen-env   # crea .env con tus propias claves
make up        # levanta todo en http://localhost:8080
make ejemplo   # opcional: una semana de datos
```

`make down` lo para y `make reset-db` borra también los datos.

## Datos de ejemplo

Al arrancar, la ingesta descarga de Renfe los trenes de hoy y de los próximos días, y sus retrasos desde ese
momento. Para ver la web con contenido sin esperar, `make ejemplo` carga una semana:

- **Son datos reales** de Renfe, del 23 de febrero al 1 de marzo de 2026: unos 9.900 trenes con sus paradas,
  retrasos y cancelaciones.
- **Las fechas no**: se mueven semanas enteras para que caigan en los últimos días, que es lo que enseña la
  web. Sirven para probar, no para sacar conclusiones.
- **Solo en una base nueva.** Si ya hay días anteriores a hoy, el comando no hace nada. Para empezar de cero:
  `make reset-db && make up && make ejemplo`.

Para analizar datos con sus fechas verdaderas, usa en su lugar `make historico`: descarga todos los días
publicados en las [releases](https://github.com/jan-rodson/open-tren/releases).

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
