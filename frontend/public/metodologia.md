# Metodología y fuentes

De dónde salen los datos de Open Tren, qué significa cada cifra y qué no se puede saber con ellas.

## Lo esencial

- **Qué trenes.** Los de Renfe de alta velocidad, larga y media distancia y regionales. Cercanías y otras
  compañías quedan fuera de la cobertura.
- **Qué es un retraso.** Un tren cuenta como retrasado si llega con 5 minutos o más. Es el límite que usa Renfe en
  [su informe de puntualidad](https://grupo.renfe.com/es/es/gobierno-y-transparencia/puntualidad-en-los-servicios/nota-metodologica-informe-puntualidad).
- **Cómo se mide.** Con el retraso anunciado por Renfe durante el viaje. La llegada real no se comprueba.
- **Qué falta.** El 29 de diciembre de 2026 Renfe dejó de incluir el retraso (`delay`) en este fichero.
  Ese día tiene datos parciales. Se siguen recogiendo horarios, posiciones y cancelaciones. Los trenes
  sin retraso conocido quedan fuera de las cifras de puntualidad.

## Fuentes

| Fuente | Qué da | Cada cuánto se recoge |
| --- | --- | --- |
| Renfe: [horarios](https://data.renfe.com/dataset/horarios-de-alta-velocidad-larga-distancia-y-media-distancia) | Qué trenes circulan cada día, sus paradas y sus horas | Cada noche, los de los 7 días siguientes |
| Renfe: [actualizaciones de viaje](https://data.renfe.com/dataset/horarios-viaje-alta-velocidad-larga-media-distancia) | Cancelaciones y actualizaciones durante el viaje. Hasta el 29 de diciembre de 2026 incluían el retraso anunciado | Cada minuto |
| Renfe: [posiciones](https://data.renfe.com/dataset/posicion-vehiculos-av-ld-md) | Dónde está cada tren | Cada 30 segundos |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | El mapa y el trazado de las vías | Cuando cambia la red |

Renfe indica que actualiza el fichero de viajes cada 30 segundos y el de posiciones cada 15.

Al abrir la web, las cifras y la lista de trenes pueden ir hasta 5 minutos por detrás de lo que se recoge. La posición
de los trenes en el mapa se renueva cada 30 segundos.

El 24 de diciembre de 2026 consultamos el [Punto de Acceso Nacional](https://nap.transportes.gob.es/) del
Ministerio de Transportes y no encontramos allí datos en directo de retrasos de Iryo u Ouigo. Renfe publica
Cercanías en un fichero aparte que Open Tren no recoge.

El 29 de diciembre, la [captura de las 12:34](https://github.com/jan-rodson/open-tren/blob/capturas/2026-12-29/11-34-18.json.gz)
incluía el retraso en 167 de 181 viajes. En la
[de las 20:02](https://github.com/jan-rodson/open-tren/blob/capturas/2026-12-29/19-02-51.json.gz)
ya no figuraba en ninguno de los 259 viajes. Las horas son de Madrid.

## Cómo se mide el retraso

Las capturas con retraso registran minutos enteros, negativos si el tren va adelantado. Con esas observaciones:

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

**La llegada real no se ve.** Los datos abiertos dan actualizaciones durante el viaje. Un tren todavía
puede ganar o perder minutos después del último anuncio. Las cifras de Open Tren cubren solo los
servicios que pudo medir y pueden diferir de las oficiales de Renfe.

**Cobertura.** Hay retrasos registrados del 17 de febrero al 13 de marzo de 2026 y del 21 al 29 de
diciembre de 2026. La recogida fue más espaciada en febrero y marzo y pasó a hacerse cada minuto
el 23 de diciembre. Del 14 de marzo al 20 de diciembre faltan capturas. Renfe no ofrece en su portal de
datos abiertos un histórico descargable de los retrasos que anunció en directo.

**Por qué faltan trenes.** Incluso antes del 29 de diciembre, Renfe dejaba trenes sin informar. Entre
ellos hay servicios que figuran en el horario ferroviario aunque se sustituyan por autobuses debido a
obras.

**Adelantos imposibles.** Se descartan los anuncios de 30 minutos de adelanto o más.

**Trenes especiales y paradas suprimidas.** Los trenes que no están en los horarios publicados no entran en las cifras. Si
un tren deja de parar en una estación, aquí la parada sigue en su recorrido.

## Usar los datos

Son abiertos, sin cuenta ni clave. Hay dos maneras:

- **Preguntar.** Cada pregunta es una dirección que contesta en JSON, con las reglas de esta página ya aplicadas, como
  `/consulta/estadisticas_puntualidad?agrupar_por=tipo`. En la web de Open Tren, `/consulta/` lista todas las preguntas. Un asistente de IA
  puede abrirlas o [conectarse por MCP](https://github.com/jan-rodson/open-tren/blob/main/docs/mcp.md), que contesta lo
  mismo.
- **Descargar.** [Un paquete `.tar.xz` por día publicado](https://github.com/jan-rodson/open-tren/releases),
  con cinco CSV: rutas, paradas, circulaciones, horarios y observaciones. Las posiciones son solo en directo.

En los CSV, cuenta cada tren una sola vez filtrando `principal` vacío. Para medir puntualidad incluye solo
trenes llegados con `con_datos` verdadero y `cancelado` falso. Si `con_datos` es falso, un `delay_segundos`
de 0 significa que se desconoce el retraso. La fecha es la del servicio, aunque el tren llegue al día
siguiente. Los archivos publicados antes del cambio de criterio del 24 de diciembre conservan el cálculo
antiguo. Al restaurarlos con `make historico`, Open Tren recalcula los retrasos a partir de las observaciones.

La licencia es [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es), la misma de Renfe. Cita la fuente así:
«Origen de los datos: Renfe Operadora, vía Open Tren», con el día de servicio y la fecha de actualización de la fuente si consta.
[Las condiciones de Renfe](https://data.renfe.com/legal) piden además no cambiar el sentido de la información y no dar a
entender que Renfe participa en lo que hagas o lo apoya. Los trazados de las vías son de OpenStreetMap, con licencia
[ODbL](https://www.openstreetmap.org/copyright).

Open Tren es un proyecto independiente, sin relación con Renfe. Los datos pueden tener errores. Si ves uno,
[cuéntalo](https://github.com/jan-rodson/open-tren/issues).
