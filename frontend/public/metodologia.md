# Metodología y fuentes

De dónde salen los datos de Open Tren, qué significa cada cifra y qué no se puede saber con ellas.

## Lo esencial

- **Qué trenes.** Los de Renfe de alta velocidad, larga y media distancia y regionales. No están Cercanías ni otras
  compañías: Iryo y Ouigo no publican sus retrasos.
- **Qué es un retraso.** Un tren cuenta como retrasado si llega con 5 minutos o más. Es el límite que usa Renfe en
  [su informe de puntualidad](https://grupo.renfe.com/es/es/gobierno-y-transparencia/puntualidad-en-los-servicios/nota-metodologica-informe-puntualidad).
- **Cómo se mide.** Con el último retraso que Renfe anuncia de cada tren. La hora a la que llega de verdad no la publica.
- **Qué falta.** Renfe no informa de uno de cada siete trenes. Más de la mitad son de líneas cortadas por obras, en las
  que se viaja por carretera. No entran en ninguna cifra: no saber si un tren ha llegado tarde no es lo mismo que llegar
  puntual.

## Fuentes

| Fuente | Qué da | Cada cuánto se recoge |
| --- | --- | --- |
| Renfe: [horarios](https://data.renfe.com/dataset/horarios-de-alta-velocidad-larga-distancia-y-media-distancia) | Qué trenes circulan cada día, sus paradas y sus horas | Cada noche, los de los 7 días siguientes |
| Renfe: [retrasos en directo](https://data.renfe.com/dataset/horarios-viaje-alta-velocidad-larga-media-distancia) | El retraso y la próxima parada de cada tren en marcha, y los cancelados | Cada minuto |
| Renfe: [posiciones](https://data.renfe.com/dataset/posicion-vehiculos-av-ld-md) | Dónde está cada tren | Cada 30 segundos |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | El mapa y el trazado de las vías | Cuando cambia la red |

No hay más: ni datos de otras webs, ni avisos de viajeros, ni correcciones a mano.

Al abrir la web, las cifras y la lista de trenes pueden ir hasta 5 minutos por detrás de lo que se recoge. La posición
de los trenes en el mapa se renueva cada 30 segundos.

**Por qué no hay otras compañías.** Los datos de todas se reúnen en el
[Punto de Acceso Nacional](https://nap.transportes.gob.es/) del Ministerio de Transportes. De Ouigo solo están los
horarios y de Iryo no hay nada (comprobado el 24 de diciembre de 2026). Si publican sus retrasos, se podrán añadir.

**Por qué no está Cercanías.** Renfe publica sus datos aparte y de momento no se recogen.

## Cómo se mide el retraso

Renfe dice en cada momento cuántos minutos de retraso lleva un tren y cuál es su próxima parada. Son minutos enteros, y
negativos si va adelantado. A partir de ahí:

1. El retraso en una parada es **el último que se anunció** mientras el tren iba hacia ella.
2. El retraso de un tren es **el de su última parada**. Si no se anunció ninguno mientras iba hacia ella, vale el último
   que se anunció de él.
3. En las cifras solo entran **los trenes que ya han llegado**, porque hasta entonces el retraso puede cambiar. Un tren se
   da por llegado cuando pasa su hora de llegada más el retraso que lleva.
4. Si se eligen un origen y un destino, las horas y el retraso son los de ese trayecto, no los del recorrido entero.
5. De una parada por la que se pasó sin recoger nada, se estima el retraso con los de las paradas de antes y de después.
   En la web lleva el signo «≈». Solo entra en las cifras si se elige esa parada como destino.

Renfe vende a menudo el mismo tren con varios números. El Avant 34262 de Figueres a Barcelona es el AVE 03162 de Figueres
a Madrid. Aquí **cada tren cuenta una vez**, aunque se puede buscar por cualquiera de sus números. Dos números son el
mismo tren si todas las paradas de uno están en el otro a la misma hora, con 5 minutos de margen.

## Qué significa cada cifra

| Cifra | Qué es |
| --- | --- |
| Trenes medidos | Los que ya han llegado y tienen un retraso conocido, sin los cancelados. Las demás cifras salen de estos |
| Con 5 min o más de retraso | Cuántos de cada 100 trenes medidos. Renfe da la cifra al revés: los que llegan con menos de 5 |
| Retraso medio | La media de todos los trenes medidos. Los que se adelantan restan, como en el informe de Renfe |
| Retraso mediano | El del tren que queda en el centro al ordenarlos por retraso: la mitad llegó con menos y la otra mitad, con más. Unos pocos trenes con horas de retraso suben mucho la media, pero no la mediana |
| Retraso medio sobre el trayecto | El retraso de cada tren dividido entre lo que dura su viaje, y la media de todos. 10 minutos en un viaje de 100 son un 10 % |
| Cancelados | Los que Renfe marca como cancelados, sin decir por qué. No son ni puntuales ni retrasados. Si solo se suprime una parte del recorrido, el tren cuenta como los demás |

El mapa, las listas y el gráfico de distribución usan cinco franjas: menos de 5 minutos, de 5 a 14, de 15 a 29, de 30 a 59
y 60 o más. Son los límites del informe de Renfe.

## Qué falta y qué puede fallar

**La llegada real no se ve.** Renfe la mide con un sistema interno que no es público. Aquí vale el último anuncio, y
después el tren aún puede ganar o perder minutos. El 23 de diciembre de 2026, en tres de cada cuatro trenes ese anuncio
fue ya de camino a la última parada; a uno de cada 14 le quedaba más de media hora de viaje. Por eso estas no son las
cifras oficiales ni tienen por qué coincidir con ellas. En las dos semanas que se han podido comparar, con el mismo
límite, aquí salían más trenes con retraso.

**Trenes de los que Renfe no informa.** Ese mismo día, desde las 10:00, faltaban los datos de 112 trenes de 803. De 90
tampoco los hay en ninguno de los otros 27 días guardados.

| Trenes | Por qué no hay datos |
| --- | --- |
| 65 | Su línea está cortada por obras y se viaja por carretera, pero Renfe mantiene el tren en sus horarios: [Soria–Madrid](https://www.renfe.com/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/plan-alternativo-carretera-soria-madrid-obras-infraestructura), [Zaragoza–Guadalajara](https://www.renfe.com/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/plan-alternativo-carretera-zaragoza-guadalajara-obras-infraestructura), [Zaragoza–Teruel–València](https://www.renfe.com/es/es/grupo-renfe/comunicacion/renfe-al-dia/avisos/plan-alternativo-carretera-zaragoza-teruel-sagunto-valencia-obras), Antequera–Ronda–Algeciras y [Xàtiva–Alcoi](https://alicanteplaza.es/alicanteplaza/alcoy-el-comtat/las-obras-del-tren-alcoy-xativa-se-alargan-nueve-meses-se-preve-su-finalizacion-en-septiembre-de-2027) |
| 8 | Son otro número de un tren que sí tiene datos, con alguna parada distinta |
| 6 | Renfe los incluye también en los horarios de Cercanías, cuyos datos no se recogen |
| 33 | No se sabe |

**Adelantos imposibles.** Renfe da a veces adelantos de varias horas, sobre todo antes de que el tren salga. Los de 30
minutos o más se descartan, como si no hubiera informado. Hasta ahora, el mayor de los que quedan es de 19 minutos.

**Días anteriores.** Se recoge cada minuto desde el 23 de diciembre de 2026. De antes hay días sueltos, recogidos con menos
frecuencia: tienen menos trenes y menos precisión. Renfe no publica los retrasos pasados, así que lo que no se recogió no
se puede recuperar.

**Trenes especiales y paradas suprimidas.** Los trenes que no están en los horarios publicados no entran en las cifras. Si
un tren deja de parar en una estación, aquí la parada sigue en su recorrido.

## Usar los datos

Son abiertos, sin cuenta ni clave. Hay dos maneras:

- **Preguntar.** Cada pregunta es una dirección que contesta en JSON, con las reglas de esta página ya aplicadas, como
  `/consulta/estadisticas_puntualidad?agrupar_por=tipo`. En [`/consulta/`](/consulta/) están todas. Un asistente de IA
  puede abrirlas o [conectarse por MCP](https://github.com/jan-rodson/open-tren/blob/main/docs/mcp.md), que contesta lo
  mismo.
- **Descargar.** [Un archivo por cada día terminado](https://github.com/jan-rodson/open-tren/releases), con sus trenes,
  paradas y retrasos en CSV.

La licencia es [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es), la misma de Renfe. Cita la fuente así:
«Origen de los datos: Renfe Operadora, vía Open Tren», con la fecha de los datos.
[Las condiciones de Renfe](https://data.renfe.com/legal) piden además no cambiar el sentido de la información y no dar a
entender que Renfe participa en lo que hagas o lo apoya. Los trazados de las vías son de OpenStreetMap, con licencia
[ODbL](https://www.openstreetmap.org/copyright).

Open Tren es un proyecto independiente, sin relación con Renfe. Los datos pueden tener errores. Si ves uno,
[cuéntalo](https://github.com/jan-rodson/open-tren/issues).
