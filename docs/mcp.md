# Consultar Open Tren desde un agente (MCP)

Open Tren tiene un servidor [MCP](https://modelcontextprotocol.io) en `/mcp`: cualquier asistente
compatible puede consultar los datos con sus propias preguntas. Es público, solo de lectura y no pide
cuenta ni clave.

## Conectarlo

En tu equipo, con el stack en marcha, la dirección es `http://localhost:8080/mcp`. En un servidor,
`https://tudominio.es/mcp`.

- **Claude Code:** `claude mcp add --transport http open-tren http://localhost:8080/mcp`
- **Claude (web, escritorio y móvil):** añádelo como conector personalizado con su dirección. Claude se
  conecta desde sus servidores, así que hace falta la pública.
- **Otros clientes:** transporte «Streamable HTTP», sin autenticación.

Preguntas de ejemplo: «¿Qué tal va hoy el AVE de Madrid a Barcelona?», «¿Cuánto se retrasó el 03162 la
semana pasada?», «¿Qué tipo de tren fue el más puntual del 1 al 13 de marzo?».

## Herramientas

| Herramienta | Para qué |
| --- | --- |
| `buscar_estaciones` | Estaciones por parte del nombre. |
| `buscar_trenes` | Trenes entre dos estaciones, de un número o de un tipo, con horario y retraso. |
| `consultar_tren` | Recorrido de un tren un día: retraso en cada parada y dónde está. |
| `estadisticas_puntualidad` | Porcentaje con retraso, media, mediana y cancelados, por día, tipo o trayecto. |
| `trenes_en_circulacion` | Trenes que circulan ahora, primero los más retrasados. |

## Qué hay que saber

- **`null` no es 0.** Renfe no informa de todos los trenes
  ([por qué](investigacion/trenes-sin-datos.md)). Los que no se conocen salen como `sin_datos` y no
  cuentan en los porcentajes.
- **`dias_sin_datos`** son los días en los que la ingesta estuvo parada.
- Las cifras usan los mismos criterios que la web: un tren va con retraso a partir de 2 minutos.
- Hasta 31 días por consulta y 100 trenes por respuesta.
- **Límite por visitante**, el mismo que la web: una búsqueda por segundo, con margen para 10 seguidas.
  Quienes lo usan desde Claude en la web comparten las direcciones de sus servidores, y por tanto el
  límite.
