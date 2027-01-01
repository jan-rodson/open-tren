# Preguntar a Open Tren desde un asistente de IA

Un asistente puede consultar los datos y contestar a tus preguntas con ellos. Es público, solo de lectura y no
pide cuenta ni clave. Hay dos formas:

- **Conectarlo** al servidor [MCP](https://modelcontextprotocol.io), en `/mcp`. Se hace una vez, y desde
  entonces consulta los datos cuando le hacen falta.
- **[Sin conectar nada](#sin-conectar-nada)**: darle una dirección, si puede abrir páginas de internet.

## Conectarlo

En tu equipo, con el stack en marcha, la dirección es `http://localhost:8080/mcp`. En un servidor,
`https://tudominio.es/mcp`.

- **Claude Code:** `claude mcp add --transport http open-tren http://localhost:8080/mcp`
- **Claude (web, escritorio y móvil):** añádelo como conector personalizado con su dirección. Claude se
  conecta desde sus servidores, así que hace falta la pública.
- **Claude Desktop sin dirección pública:** como [servidor local](#claude-desktop-en-tu-equipo).
- **Otros clientes:** transporte «Streamable HTTP», sin autenticación.

Preguntas de ejemplo: «¿Qué tal va hoy el AVE de Madrid a Barcelona?», «¿Cuánto se retrasó el 03162 la
semana pasada?», «¿Qué tipo de tren fue el más puntual del 1 al 13 de marzo?», «Enséñame en un gráfico
el retraso medio por trayecto de este mes».

### Claude Desktop en tu equipo

La app puede arrancar ella misma el servidor desde el repo, con el stack en marcha y
[uv](https://docs.astral.sh/uv/) instalado. En **Settings > Developer > Edit Config**, añade `mcpServers`
junto a las claves que ya haya:

```json
{
  "mcpServers": {
    "open-tren": {
      "command": "/ruta/a/uv",
      "args": [
        "run", "--directory", "/ruta/a/open-tren",
        "python", "-c", "from src.servidor_mcp.servidor import mcp; mcp.run()"
      ]
    }
  }
}
```

Las dos rutas tienen que ser completas; `which uv` da la primera. Después, cierra la app del todo y vuelve a
abrirla. Si la web no está en el puerto 8080, añade
`"env": {"API_URL": "http://localhost:PUERTO/rest/v1"}`; los enlaces de los gráficos seguirán apuntando al
8080.

## Sin conectar nada

Dale al asistente la dirección de la guía, `https://tudominio.es/llms.txt`, junto con tu pregunta. En ella
encuentra las mismas herramientas como páginas normales, que contestan en JSON. También las puedes abrir tú:

```
http://localhost:8080/consulta/estadisticas_puntualidad?agrupar_por=tipo
```

`/consulta/` explica todas, con sus argumentos, y si una dirección tiene un error la respuesta dice cómo
corregirla. El asistente las abre desde sus servidores: la de tu equipo no le vale, hace falta la pública.

## Herramientas

| Herramienta | Para qué |
| --- | --- |
| `buscar_estaciones` | Estaciones por parte del nombre. |
| `buscar_trenes` | Trenes entre dos estaciones, de un número o de un tipo, con horario y retraso. |
| `consultar_tren` | Recorrido de un tren un día: retraso en cada parada y dónde está. |
| `estadisticas_puntualidad` | Porcentaje con retraso, media, mediana y cancelados, por día, tipo o trayecto. |
| `trenes_en_circulacion` | Trenes que circulan ahora, primero los más retrasados. |
| `grafico_puntualidad` | Gráfico del porcentaje con retraso o del retraso medio, por día, tipo o trayecto. |
| `grafico_tren` | Gráfico del retraso de un tren en cada parada. |

## Gráficos

Cada gráfico se puede ver de dos formas, con la misma página:

- **Dentro del chat**, en los clientes compatibles con
  [MCP Apps](https://modelcontextprotocol.io/extensions/client-matrix): Claude (web y escritorio),
  ChatGPT, VS Code, Cursor y otros.
- **En el navegador**, con el enlace que acompaña siempre a la respuesta. Es la forma de verlos en Claude
  Code y en los clientes de terminal. Se puede guardar o compartir: la dirección lleva la consulta, con
  las fechas fijas, y los datos se leen al abrirla.

Tienen la misma apariencia que la web: en el navegador usan el tema que hayas elegido en ella y en el
chat, el del chat. Un día o una parada sin datos sale como un hueco, no como un 0. Los que comparan tipos o trayectos
muestran los 10 con más trenes.

## Qué hay que saber

- **`null` no es 0.** Renfe no informa de todos los trenes. Los que no se conocen salen como `sin_datos` y
  no cuentan en los porcentajes.
- **`dias_sin_datos`** son los días sin retrasos registrados. También puede pasar con la ingesta en
  marcha: Renfe dejó de publicar el campo de retraso en estos datos el 29 de diciembre de 2026.
- Las cifras usan los mismos criterios que la web: un tren cuenta como retrasado si llega con 5 minutos o más, y
  hasta que no llega no cuenta. Están explicados en la [metodología](../frontend/public/metodologia.md).
- Hasta 31 días por consulta y 100 trenes por respuesta.
- **Límite por visitante**, el mismo que la web: una búsqueda por segundo, con margen para 10 seguidas.
  Quienes lo usan desde Claude en la web comparten las direcciones de sus servidores, y por tanto el
  límite.
