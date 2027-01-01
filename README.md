# Open Tren

[![CI](https://github.com/jan-rodson/open-tren/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/jan-rodson/open-tren/actions/workflows/ci.yml)

Histórico abierto de puntualidad de los trenes de Renfe en España, con un mapa de los trenes en marcha.

**Cobertura de retrasos.** El 29 de diciembre de 2026 Renfe dejó de incluir el retraso en los datos abiertos de
alta velocidad, larga y media distancia. Ese día tiene datos parciales. Open Tren sigue recogiendo horarios,
posiciones y cancelaciones. Cuando falta el retraso, aparece como desconocido.

Puedes consultar los datos de tres formas:

- **La web**, con un mapa de los trenes en marcha y gráficos por fechas, trayecto o tipo de tren.
- **Un asistente de IA**, como Claude o ChatGPT, [conectado a los datos o solo abriendo una
  dirección](docs/mcp.md).
- **Los datos**, en CSV: [un paquete por día de servicio](https://github.com/jan-rodson/open-tren/releases).

Incluye la alta velocidad, la larga y media distancia y los regionales de Renfe, no Cercanías ni otras
compañías. Hay retrasos guardados del 17 de febrero al 13 de marzo y del 21 al 29 de diciembre de 2026,
con distinta cobertura según el día.

De dónde salen los datos, qué significa cada cifra, qué falta y por qué no son las oficiales de Renfe:
**[Metodología y fuentes](frontend/public/metodologia.md)**.

## Probarlo

Hace falta Docker con Compose v2 (o Podman con las órdenes de Docker) y `make`.

```bash
git clone https://github.com/jan-rodson/open-tren && cd open-tren
make gen-env     # crea .env, con la contraseña de tu base de datos
make up          # levanta todo; la primera vez tarda unos minutos
make historico   # opcional: carga los días anteriores
```

- **Web:** <http://localhost:8080>
- **API:** <http://localhost:8080/rest/v1/>
- **MCP:** <http://localhost:8080/mcp>. En Claude Code:
  `claude mcp add --transport http open-tren http://localhost:8080/mcp`

La base empieza vacía y en menos de un minuto tiene los trenes de hoy. `make` enseña el resto de órdenes:
parar, copiar la base, abrir una consola SQL… Las opciones están explicadas en [`.env.example`](.env.example).

## Cómo funciona

```
Renfe ──▶ ingesta (Python) ──▶ PostgreSQL ──▶ API de solo lectura ──▶ web, asistentes de IA y copia diaria
```

La ingesta descarga las posiciones cada 30 segundos, las actualizaciones de viaje cada minuto y los horarios cada noche, y es lo
único que escribe en la base. Lo demás solo lee. Todo cabe en un [`compose.yaml`](compose.yaml), que sirve igual
en tu equipo que en un servidor. Los detalles, en [Arquitectura](docs/arquitectura.md).

## Documentación

| | |
| --- | --- |
| [Metodología y fuentes](frontend/public/metodologia.md) | De dónde salen los datos y qué significa cada cifra |
| [Preguntar desde un asistente de IA](docs/mcp.md) | Cómo conectarlo y qué puede contestar |
| [Arquitectura](docs/arquitectura.md) | Las piezas, las tablas y la API |
| [Decisiones técnicas](docs/decisiones.md) | Por qué es así |
| [Colaborar](CONTRIBUTING.md) | Preparar el equipo, normas y tests |
| [Publicarlo en un servidor](docs/despliegue.md) | Con HTTPS, copias y avisos |
| [Railway](docs/railway.md) | Donde corre este proyecto |
| [Pendiente](TODO.md) | Lo que falta |

## Licencias

- **Código:** [MIT](LICENSE).
- **Datos:** Renfe Operadora, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es). Origen:
  [Renfe Data](https://data.renfe.com/). [Condiciones de reutilización](https://data.renfe.com/legal).
- **Mapa y trazados de las vías:** © colaboradores de OpenStreetMap,
  [ODbL](https://www.openstreetmap.org/copyright).

Es un proyecto independiente, sin relación con Renfe.
