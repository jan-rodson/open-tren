# Por qué hay trenes sin datos de retraso

**Fecha:** 22 de diciembre de 2026

Cerca de un tercio de los viajes del GTFS no aparece nunca en el GTFS-RT. El dashboard los
contaba como puntuales, así que el porcentaje con retraso salía muy bajo.

## No es una cuestión de puntualidad

El feed sí informa de trenes en hora. Entre el 18 de febrero y el 12 de marzo, de los 1.535
trenes que circularon al menos 8 días, 892 aparecen más del 90 % de los días y 398, menos del
10 %. Apenas hay casos intermedios: Renfe informa de unos trenes y de otros no.

## Causas

El 11 de marzo de 2026 faltaban 493 de 1.540 viajes sin cancelar:

| Causa | Viajes |
| --- | --- |
| El mismo tren con otro número comercial | 216 |
| No aparece ningún día | 192 |
| Trayecto de menos de una hora, visto otros días | 59 |
| Trayecto más largo, visto otros días | 26 |

- **El mismo tren con otro número.** Renfe vende como Avant o Regional parte del recorrido de
  otro tren: el Avant 34262 Figueres–Barcelona es el AVE 03162 Figueres–Madrid. Tienen las
  mismas paradas a las mismas horas, y el feed solo informa del principal. Sus números suelen
  empezar por 34, 37 o 38.
- **No aparece ningún día.** 112 de los 192 pasan por líneas para las que Renfe anuncia
  transporte por carretera: Antequera–Málaga y Algeciras, Zaragoza–Guadalajara,
  Zaragoza–Teruel–Sagunto y Soria. De los otros 80 (València–Alcoi, Tarragona–Salou,
  Cerbère–Portbou…) no se conoce el motivo.
- **Vistos otros días.** Las capturas de febrero y marzo se hicieron cada 30-60 minutos, y un
  tren corto cabe entre dos. Con la captura cada minuto casi desaparece: el 22 de diciembre,
  de 40 trenes que salieron entre las 10:45 y las 12:30 y ya habían llegado, faltaban 14, y
  11 eran el mismo tren con otro número.

## Consecuencia

Solo se cuentan los trenes de los que se sabe algo (ADR-016), y cada uno una vez, aunque tenga
varios números (ADR-017). En febrero y marzo el porcentaje con más de 2 minutos de retraso pasa
del 49 % al 74 %.

El 11 de marzo los 1.546 viajes del GTFS eran 1.187 trenes. Sin contar los cancelados, había
datos de 903 y faltaban los de 278. Algunos se veían en el feed con todos sus números: el
Barcelona–Vigo 00622 llega como `006221`, `006222`, `006223` y `006225`.
