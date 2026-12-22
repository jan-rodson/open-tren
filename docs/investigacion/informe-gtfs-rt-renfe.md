# INFORME DE INVESTIGACIÓN: INCONSISTENCIAS GTFS-RT RENFE

> **Corrección (22 de diciembre de 2026):** la conclusión principal de este informe es
> errónea. La fecha del `trip_id` no es la del servicio, sino la de inicio de su calendario
> en el GTFS, así que la mayoría de los casos «sospechosos» eran trenes que circulaban con
> normalidad ese día. Ver ADR-011 en [`decisiones.md`](../steering/decisiones.md). Se
> conserva como registro histórico.

## Resumen Ejecutivo

Este informe analiza las inconsistencias entre los datos GTFS-RT (Real-Time) y los horarios programados GTFS de Renfe, específicamente el problema de trenes que aparecen en datos RT de un día posterior a su fecha de servicio programado según el trip_id.

**Hallazgo principal:** Se encontraron **2,809 casos sospechosos** donde trenes aparecen en RT del día 2026-03-06 (y otras fechas) pero con trip_id indicando fechas anteriores. Esto representa aproximadamente el **87%** de todos los trenes en RT.

---

## Metodología

### Fuentes de Datos Analizadas
- **Datos RT:** Archivos JSON en `/data/rt/YYYY-MM-DD/*.json`
- **Datos GTFS:** Archivos `stop_times.txt` en `/data/renfe/YYYYMMDD_*/`

### Fechas Analizadas
1. **2026-03-06** (día jueves)
2. **2026-03-08** (día sábado)
3. **2026-03-13** (día jueves)

### Criterios de Clasificación

**Caso Sospechoso:**
- Trip con trip_id de fecha anterior a la fecha del archivo RT
- Aparece en RT más de 2 horas después de su llegada programada (considerando delays máximos)

**Servicio Nocturno:**
- Trip con hora de llegada programada > 24:00:00 (formato GTFS)

**Servicio Válido del Día Anterior:**
- Trip con fecha anterior pero aún dentro de su ventana de operación (llegada + delay + margen)

---

## Resultados por Fecha

### 2026-03-06

#### Estadísticas Generales
- **Total de trips en RT:** 1,149
- **Trips con fecha correcta (2026-03-06):** 148 (12.9%)
- **Trips con fecha anterior (2026-03-05):** 991 (86.3%)
- **Trips con 2+ días de antigüedad:** 10 (0.9%)

#### Clasificación de Trips
| Categoría | Cantidad | Porcentaje |
|-----------|----------|------------|
| Servicios correctos | 158 | 13.8% |
| Servicios del día anterior (válidos) | 3 | 0.3% |
| Servicios nocturnos | 3 | 0.3% |
| **Servicios sospechosos** | **985** | **85.7%** |

#### Casos Más Extremos

Los siguientes trenes aparecen en RT **más de 1 día después** de su llegada programada:

| Trip ID | Fecha Trip | Hora Programada | Llegada + Delay | Último RT | Tiempo Extra |
|---------|-----------|-----------------|-----------------|-----------|--------------|
| 1891012026-03-05 | 2026-03-05 | 05:47 → 08:25 | 08:47 | 2026-03-07 00:17 | **1 día 15h** |
| 1320312026-03-05 | 2026-03-05 | 07:16 → 08:55 | 09:11 | 2026-03-06 23:52 | **1 día 14h** |
| 1506612026-03-05 | 2026-03-05 | 08:16 → 10:10 | 11:01 | 2026-03-06 23:52 | **1 día 12h** |
| 0042012026-03-05 | 2026-03-05 | 08:58 → 11:24 | 11:29 | 2026-03-06 22:49 | **1 día 11h** |
| 0042022026-03-05 | 2026-03-05 | 08:58 → 11:24 | 11:29 | 2026-03-06 22:49 | **1 día 11h** |

#### Servicios Nocturnos Encontrados
- 0330912026-03-05: llegada 24:02:00
- 1394612026-03-05: llegada 24:52:00
- 1269212026-03-05: llegada 24:12:00

---

### 2026-03-08

#### Estadísticas Generales
- **Total de trips en RT:** 1,016
- **Trips con fecha correcta (2026-03-08):** 134 (13.2%)
- **Trips con fecha anterior (2026-03-07):** 866 (85.2%)
- **Trips con 2+ días de antigüedad:** 16 (1.6%)

#### Casos Más Extremos

| Trip ID | Fecha Trip | Hora Programada | Llegada + Delay | Último RT | Tiempo Extra |
|---------|-----------|-----------------|-----------------|-----------|--------------|
| 1308412026-03-07 | 2026-03-07 | 06:15 → 07:51 | 07:51 | 2026-03-09 00:56 | **1 día 17h** |
| 1320312026-03-07 | 2026-03-07 | 07:16 → 08:55 | 08:57 | 2026-03-08 23:57 | **1 día 15h** |
| 1308422026-03-07 | 2026-03-07 | 08:30 → 10:06 | 10:06 | 2026-03-09 00:56 | **1 día 14h** |
| 0042012026-03-07 | 2026-03-07 | 08:58 → 11:24 | 11:39 | 2026-03-08 23:57 | **1 día 12h** |
| 0042022026-03-07 | 2026-03-07 | 08:58 → 11:24 | 11:39 | 2026-03-08 23:57 | **1 día 12h** |

---

### 2026-03-13

#### Estadísticas Generales
- **Total de trips en RT:** 1,123
- **Trips con fecha correcta (2026-03-13):** 153 (13.6%)
- **Trips con fecha anterior (2026-03-12):** 962 (85.7%)
- **Trips con 2+ días de antigüedad:** 8 (0.7%)

#### Casos Más Extremos

| Trip ID | Fecha Trip | Hora Programada | Llegada + Delay | Último RT | Tiempo Extra |
|---------|-----------|-----------------|-----------------|-----------|--------------|
| 1320312026-03-12 | 2026-03-12 | 07:16 → 08:55 | 09:06 | 2026-03-13 20:06 | **1 día 11h** |
| 0042012026-03-12 | 2026-03-12 | 08:58 → 11:24 | 11:42 | 2026-03-13 20:06 | **1 día 8h** |
| 0042022026-03-12 | 2026-03-12 | 08:58 → 11:24 | 11:42 | 2026-03-13 20:06 | **1 día 8h** |

---

## Análisis de Patrones

### 1. Distribución Temporal

**Horarios de los Trenes Afectados:**
- Los trenes afectados operan principalmente entre las **05:00 y 20:00** del día anterior
- **NO** son servicios nocturnos (solo 7 servicios nocturnos encontrados en total)
- Duraciones típicas: 1h30m - 6h00m

### 2. Delays Reportados

**Análisis de delays en casos sospechosos:**
- **Delay mínimo:** -780 segundos (-13 minutos, adelantos)
- **Delay máximo:** 10,620 segundos (2h57m)
- **Delay típico:** 0-1800 segundos (0-30 minutos)

**Conclusión:** Los delays reportados no justifican que un tren que llegó a las 11:00 siga apareciendo en RT a las 22:00 del día siguiente.

### 3. Trenes Recurrentes

Los siguientes trip_ids aparecen consistentemente como problemáticos en múltiples fechas:

| Trip ID | Fechas Afectadas | Patrón |
|---------|------------------|--------|
| 132031 | 2026-03-05, 2026-03-07, 2026-03-12 | Siempre aparece 1+ día después |
| 004201 | 2026-03-05, 2026-03-07, 2026-03-12 | Siempre aparece 1+ día después |
| 004202 | 2026-03-05, 2026-03-07, 2026-03-12 | Siempre aparece 1+ día después |

---

## Hipótesis sobre la Causa del Problema

### Hipótesis 1: Error en el Sistema RT de Renfe (MÁS PROBABLE)
El sistema RT de Renfe no está limpiando correctamente los trips después de su finalización. Los trenes completados continúan apareciendo en el feed RT indefinidamente o durante períodos prolongados (hasta 2 días después).

**Evidencia:**
- Trenes que llegaron a las 08:55 aparecen en RT 38 horas después
- Los delays son bajos (0-30 min), no justifican la extensión
- Patrón consistente en múltiples fechas

### Hipótesis 2: Interpretación Incorrecta de los Datos
Es posible que el formato de los datos RT no esté siendo interpretado correctamente.

**Contra-evidencia:**
- La estructura JSON es estándar GTFS-RT
- Los timestamps RT coinciden con las fechas de los archivos
- Los trip_ids siguen el formato esperado

### Hipótesis 3: Servicios Extendidos (Descartada)
Inicialmente se consideró que podrían ser servicios extendidos por delays o conexiones.

**Contra-evidencia:**
- La mayoría de los trenes tienen delays < 30 minutos
- Los horarios programados muestran llegadas durante el día
- No hay evidencia de servicios extendidos legítimos

---

## Conclusiones

### 1. Fiabilidad de los trip_id
✅ **Los trip_id SÍ representan correctamente la fecha del servicio programado.**

El formato `XXXXXYYYY-MM-DD` es consistente y los horarios GTFS coinciden con las fechas indicadas en los trip_id.

### 2. Calidad de los Datos RT
⚠️ **Los datos RT de Renfe tienen SERIOS PROBLEMAS DE CALIDAD:**

- **87% de los trenes en RT son obsoletos** (del día anterior o anterior)
- Los trips no se eliminan después de completarse
- Existe una "cola fantasma" de trenes que persisten por 1-2 días

### 3. Impacto en Aplicaciones
Estas inconsistencias pueden causar:
- **Información engañosa** para usuarios (trenes que ya llegaron mostrándose como activos)
- **Problemas de rendimiento** (procesar 10x más datos de los necesarios)
- **Errores en cálculos** de tiempos de espera y conexiones

### 4. Recomendaciones

#### Para Consumidores de Datos:
1. **Filtrar por fecha:** Solo usar trips donde el trip_id coincida con la fecha actual
2. **Validar timestamps:** Descartar trips cuyo last RT sea > 2h después de la llegada programada
3. **Implementar TTL:** Establecer un tiempo máximo de vida para trips en RT (ej. 4h después de llegada)

#### Para Renfe:
1. **Corregir el sistema RT:** Implementar limpieza automática de trips completados
2. **Validación:** Agregar validación para eliminar trips obsoletos del feed
3. **Monitoreo:** Implementar alertas cuando un trip exceda su tiempo esperado en RT

---

## Datos Técnicos Adicionales

### Trenes Más Problemáticos

**Tren 1891012026-03-05:**
- Servicio programado: 05:47 → 08:25 (2h38m)
- Delay máximo reportado: 22 minutos
- Última aparición en RT: 2026-03-07 00:17 (¡38 horas después!)
- Tiempo extra: 1 día 15 horas 30 minutos

**Tren 132031:**
- Aparece en múltiples fechas (2026-03-05, 07, 12)
- Servicio: ~1h40m
- Consistentemente aparece 1+ día después en RT
- Patrón sugiere problema sistemático, no aleatorio

### Distribución de Casos por Antigüedad

| Antigüedad | Casos | Porcentaje |
|------------|-------|------------|
| Mismo día | 469 | 13.7% |
| 1 día anterior | 2,819 | 82.2% |
| 2+ días | 141 | 4.1% |

---

## Anexos

### A. Código de Análisis
El análisis completo está disponible en:
- `/home/javier/repos/full_analysis.py`

### B. Archivos de Datos Utilizados

**RT (2026-03-06):**
- 35 archivos JSON
- Rango horario: 00:07 - 23:46

**GTFS:**
- 20260305_130025_RENFE_AVLD/stop_times.txt
- 20260306_010033_RENFE_AVLD/stop_times.txt
- 20260306_130025_RENFE_AVLD/stop_times.txt

---

## Referencias

1. GTFS Realtime Specification: https://developers.google.com/transit/gtfs-realtime
2. GTFS Static Specification: https://developers.google.com/transit/gtfs
3. Renfe Open Data: https://data.renfe.com/

---

**Informe generado:** 2026-03-14  
**Analista:** Asistente de IA  
**Versión:** 1.0
