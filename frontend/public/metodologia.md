# Metodología y fuentes

De dónde salen los datos de Open Tren, qué significa cada cifra y qué no se puede saber con ellas.

## Lo esencial

- **Qué trenes.** Los de Renfe de alta velocidad, larga y media distancia y regionales. No están Cercanías ni otras
  compañías, como Iryo u Ouigo.
- **Qué días.** Del 17 de febrero al 13 de marzo de 2026 y desde el 21 de diciembre de 2026.
- **Qué es un retraso.** Un tren cuenta como retrasado si lleva más de 2 minutos.
- **Qué falta.** Renfe no informa de uno de cada cuatro trenes. No entran en ninguna cifra: no saber si un tren ha
  llegado tarde no es lo mismo que llegar puntual.
- **No son las cifras oficiales.** Renfe mide la llegada de otra manera y las suyas salen mejores. Más abajo están
  comparadas.

## Fuentes

| Fuente | Qué da | Cada cuánto se recoge |
| --- | --- | --- |
| Renfe: [horarios](https://data.renfe.com/dataset/horarios-de-alta-velocidad-larga-distancia-y-media-distancia) | Qué trenes circulan cada día, sus paradas y sus horas | Cada noche, los de los 7 días siguientes |
| Renfe: [retrasos en directo](https://data.renfe.com/dataset/horarios-viaje-alta-velocidad-larga-media-distancia) | El retraso y la próxima parada de cada tren en marcha, y los cancelados | Cada minuto |
| Renfe: [posiciones](https://data.renfe.com/dataset/posicion-vehiculos-av-ld-md) | Dónde está cada tren | Cada 30 segundos |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | El mapa y el trazado de las vías | Cuando cambia la red |

No hay más: ni datos de otras webs, ni avisos de viajeros, ni correcciones a mano.

## Cómo se mide el retraso

Renfe dice en cada momento cuántos minutos de retraso lleva un tren y cuál es su próxima parada. Son minutos enteros, y
negativos si va adelantado. A partir de ahí:

1. El retraso en una parada es **el último que se anunció** mientras el tren iba hacia ella.
2. El retraso de un tren es el de su última parada. Si aún no ha llegado, el último conocido.
3. Si se elige un origen y un destino, las horas y el retraso son los de ese trayecto, no los del recorrido entero.
4. De una parada por la que se pasó sin recoger nada, se estima el retraso con los de las paradas de antes y de después.
   En la web lleva el signo «≈».
5. Si un tren retrasado desaparece de los datos antes de su hora de llegada, y 10 minutos después sigue sin aparecer, se
   da por recuperado: su retraso pasa a 0. Es una suposición. Le pasa a uno de cada 20 trenes y, de los que luego vuelven
   a aparecer, la mitad lo hace en hora.

Renfe vende a menudo el mismo tren con varios números. El Avant 34262 de Figueres a Barcelona es el AVE 03162 de Figueres
a Madrid. Aquí **cada tren cuenta una vez**, aunque se puede buscar por cualquiera de sus números. Dos números son el
mismo tren si todas las paradas de uno están en el otro a la misma hora, con 5 minutos de margen.

## Qué significa cada cifra

| Cifra | Qué es |
| --- | --- |
| Trenes con datos | Los que ya han salido, no se han cancelado y tienen un retraso conocido. Las demás cifras salen de estos |
| Con retraso | Los que llevan más de 2 minutos |
| % con retraso | Con retraso, de cada 100 trenes con datos |
| Retraso medio | La media en minutos de todos los trenes con datos. Los que van adelantados restan |
| % del trayecto | Qué parte de la duración del viaje supone el retraso, de media. 10 minutos en un viaje de 100 son un 10 % |
| Cancelados | Los que Renfe marca como cancelados. Se cuentan aparte, y no son ni puntuales ni retrasados. Si solo se suprime una parte del recorrido, el tren cuenta como los demás |

En el mapa y en las listas, el verde llega hasta 2 minutos, el amarillo va de 3 a 10 y el rojo es más de 10.

## Qué falta y qué puede fallar

**Trenes de los que Renfe no informa.** El 11 de marzo de 2026 circularon 1.181 trenes y faltaban los datos de 278. De
177 no se supo nada ningún día de febrero ni de marzo. Más de la mitad son de líneas en las que Renfe anunciaba
transporte por carretera: Antequera–Málaga y Algeciras, Zaragoza–Guadalajara, Zaragoza–Teruel–Sagunto y Soria. Del resto
no se conoce el motivo. Los otros 101 se habían visto otros días: la mayoría eran viajes cortos, que cabían entre dos
recogidas.

**Días sin datos o con pocos.** Renfe no guarda el histórico: lo que no se recoge en el momento se pierde.

| Días | Qué pasó |
| --- | --- |
| Del 17 de febrero al 13 de marzo de 2026 | Se recogía cada 30-60 minutos. Hay datos de tres de cada cuatro trenes, menos el 17 de febrero (20 %) y el 7 de marzo (31 %) |
| Del 14 de marzo al 20 de diciembre de 2026 | No se recogió nada |
| 21 y 22 de diciembre de 2026 | Se recogió una parte del día: hay datos del 25 % y del 60 % de los trenes |
| Desde el 23 de diciembre de 2026 | Se recoge cada minuto |

**Adelantos imposibles.** Renfe da a veces retrasos muy negativos, de hasta nueve horas. Son dos de cada mil trenes y de
momento cuentan en las medias, que bajan unas dos décimas de minuto.

**Trenes especiales y paradas suprimidas.** Los trenes que no están en los horarios publicados no aparecen. Si un tren
deja de parar en una estación, aquí la parada sigue en su recorrido.

## Comparación con las cifras de Renfe

Renfe publica cada mes un [informe de puntualidad](https://grupo.renfe.com/es/es/gobierno-y-transparencia/puntualidad-en-los-servicios),
con [su propia metodología](https://grupo.renfe.com/es/es/gobierno-y-transparencia/puntualidad-en-los-servicios/nota-metodologica-informe-puntualidad).
No miden lo mismo:

| | Renfe | Open Tren |
| --- | --- | --- |
| Qué mide | La llegada al destino, según su sistema interno | El último retraso que Renfe anunció en directo antes de llegar |
| Cuándo es puntual | Con menos de 5 minutos. También da 10, 15, 30 y 60 | Con 2 minutos o menos |
| Detalle | Por meses y grupos de trenes | Cada tren, cada día |

Con el mismo margen, esto es lo que sale en las dos semanas completas que se pueden comparar, del 23 de febrero al 8 de
marzo de 2026. Las cifras de Renfe son las de su informe, consultado el 23 de diciembre:

| Trenes que llegan con menos de… | 5 min | 10 min | 30 min | 60 min |
| --- | --- | --- | --- | --- |
| AVE y larga distancia, según Renfe | 48 % | 64 % | 90 % | 98 % |
| AVE y larga distancia, según Open Tren | 31 % | 50 % | 87 % | 97 % |
| Avant, según Renfe | 77 % | 87 % | 98 % | 100 % |
| Avant, según Open Tren | 58 % | 81 % | 97 % | 99 % |
| Regionales y media distancia, según Renfe | 45 % | 67 % | 90 % | 98 % |
| Regionales y media distancia, según Open Tren | 33 % | 49 % | 80 % | 95 % |

Las dos coinciden en que los Avant son los más puntuales, y se parecen en los retrasos largos. En los cortos, aquí salen
más. Recoger cada 30-60 minutos explica una parte. Lo demás no se sabe con certeza: lo más probable es que muchos trenes
recuperen unos minutos justo antes de llegar, y eso no se ve en directo. Tampoco sabemos qué trenes incluye Renfe en cada
grupo; el reparto de los de aquí es nuestro.

En la práctica: para saber qué porcentaje llegó a su hora, vale más la cifra de Renfe. Para comparar trenes, trayectos y
días, o ver qué pasó con uno concreto, sirven estos datos.

## Usar los datos

Son abiertos, sin cuenta ni clave. En la web están en:

- `/consulta/`: preguntas con una dirección, como `/consulta/estadisticas_puntualidad?agrupar_por=tipo`. Contestan en JSON
  y con las reglas de esta página ya aplicadas.
- `/mcp`: las mismas preguntas para un asistente de IA con
  [MCP](https://github.com/jan-rodson/open-tren/blob/main/docs/mcp.md).
- `/rest/v1/`: las tablas enteras. Esa misma dirección las explica y da las tres reglas para no equivocarse con ellas.

Y en GitHub, [un archivo CSV por cada día terminado](https://github.com/jan-rodson/open-tren/releases).

La licencia es [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es), la misma de Renfe. Cita la fuente así:
«Origen de los datos: Renfe Operadora, vía Open Tren», con la fecha de los datos.
[Las condiciones de Renfe](https://data.renfe.com/legal) piden además no cambiar el sentido de la información y no dar a
entender que Renfe participa en lo que hagas o lo apoya. Los trazados de las vías son de OpenStreetMap, con licencia
[ODbL](https://www.openstreetmap.org/copyright).

Open Tren es un proyecto independiente, sin relación con Renfe. Los datos pueden tener errores. Si ves uno,
[cuéntalo](https://github.com/jan-rodson/open-tren/issues).
