# Análisis de Patrones GTFS-RT de Renfe

**Dataset:** 528 snapshots de GTFS-RT (19 feb - 7 mar 2026)  
**GTFS estático:** google_transit_20260306_170401.zip

---

## Estadísticas Generales

| Métrica | Valor |
|---------|-------|
| Snapshots analizados | 528 |
| Trip IDs únicos | 16,611 |
| Total delays registrados | 95,106 |
| Delay promedio | 743.8s (12.4 min) |
| Delay máximo | 17,460s (291 min) |
| Delay mínimo | -41,640s (-694 min) |
| Trip IDs en múltiples días | 13,913 (84%) |

### Top Fechas de Servicio (por trip_id)

| Fecha | Trip IDs |
|-------|----------|
| 2026-02-26 | 1,133 |
| 2026-03-03 | 1,121 |
| 2026-02-25 | 1,119 |
| 2026-03-05 | 1,119 |
| 2026-02-24 | 1,107 |

---

## Hallazgo Crítico: Trip ID vs Fecha Real

### Análisis del Tren 08335

Mi hermano viajó el **6 de marzo de 2026** en el tren 08335. Estos son los datos capturados:

| Fecha captura | Archivo | trip_id | Retraso |
|---------------|---------|---------|---------|
| 2026-03-06 | 11-32-13.json | `0833512026-03-05` | 60s (1 min) |
| 2026-03-06 | 12-40-32.json | `0833512026-03-05` | 420s (7 min) |
| 2026-03-06 | 13-39-53.json | `0833512026-03-05` | 660s (11 min) |

**Observación:** El `trip_id` contiene `2026-03-05`, pero la captura es del **6 de marzo**. El tren fue acumulando retraso progresivamente durante el día.

### Evolución del Tren 08335 (últimas capturas)

| Día servicio | trip_id | Primera captura | Última captura | Retrasos registrados |
|--------------|---------|-----------------|----------------|---------------------|
| 2026-02-19 | `0833512026-02-19` | 20 feb 14:09 | 20 feb 13:22 | 780, 900 |
| 2026-02-20 | `0833512026-02-20` | 21 feb 13:14 | 21 feb 11:42 | 540, 60, 360, 120 |
| 2026-02-21 | `0833512026-02-21` | 22 feb 11:34 | 22 feb 13:56 | 180, 120, 1260, 1260, 420 |
| ... | ... | ... | ... | ... |
| 2026-03-05 | `0833512026-03-05` | **06 mar 11:32** | **06 mar 13:39** | **60, 420, 660** |

**Patrón:** Los trip_ids se capturan el día siguiente al servicio. El trip_id `0833512026-03-05` indica "servicio que inició el 5 de marzo", pero las capturas son del 6 de marzo.

---

## Estructura de IDs

### Trip ID

```
{trip_short_name}{variante}{fecha_inicio_servicio}

Ejemplo: 0833512026-03-05
         └─┬─┘└┬┘└────┬───┘
           │   │       │
           │   │       └─ Fecha inicio servicio: 2026-03-05
           │   └───────── Variante: 1
           └───────────── Número tren: 08335
```

### Service ID (GTFS estático)

```
{fecha_inicio}{fecha_fin}{trip_short_name}{variante}

Ejemplo: 2026-03-052026-04-30083351
         └────┬───┘└────┬───┘└──┬──┘└┬┘
              │         │       │    │
              │         │       │    └─ Variante: 1
              │         │       └────── Número tren: 08335
              │         └────────────── Fin: 2026-04-30
              └──────────────────────── Inicio: 2026-03-05
```

Para el tren 08335:
- **Service ID:** `2026-03-052026-04-30083351`
- **Rango:** 5 de marzo al 30 de abril de 2026
- **Operación:** Todos los días (L-D)
- **Mismo trip_id** (`0833512026-03-05`) para todo el servicio

---

## Variantes del Tren 00190 (Ejemplo Completo)

El tren 00190 (ALVIA Madrid → Badajoz) tiene 4 variantes:

### Variante 1 (001901)

**Trip ID:** `0019012026-03-06`  
**Service ID:** `2026-03-062026-04-01001901`  
**Horario:** 8:30 → 13:26 (11 paradas)  
**Ruta ID:** `1700037606GL023`

| Stop | Estación | Llegada | Salida | Pickup | Drop-off |
|------|----------|---------|--------|--------|----------|
| 1 | Madrid-Chamartín | 8:30 | 8:30 | 0 | 1 |
| 2 | Madrid-Atocha | 8:43 | 8:51 | 0 | 1 |
| 3 | Leganés | 9:07 | 9:08 | 0 | 1 |
| 4 | Torrijos | 9:47 | 9:48 | 0 | 0 |
| 5 | Talavera De La Reina | 10:15 | 10:17 | 0 | 0 |
| 6 | Oropesa De Toledo | 10:38 | 10:39 | 0 | 0 |
| 7 | Navalmoral De La Mata | 10:59 | 11:00 | 0 | 0 |
| 8 | Monfragüe-Plasencia | 11:31 | 11:32 | 0 | 0 |
| 9 | Cáceres | 12:08 | 12:10 | 0 | 0 |
| 10 | Mérida | 12:42 | 12:47 | 0 | 0 |
| 11 | Montijo | 13:03 | 13:04 | 0 | 0 |
| 12 | Badajoz | 13:26 | 13:26 | 1 | 0 |

**Calendar:** Lunes-Domingo (2026-03-06 a 2026-04-01)  
**Excepciones (type 2 = NO opera):** Viernes y Sábados

### Variante 2 (001902)

**Trip ID:** `0019022026-03-06`  
**Service ID:** `2026-03-062026-04-01001902`  
**Horario:** 8:30 → 13:26 (MISMO que 001901)

**Diferencia:** Configuración de paradas intermedias

| Stop Sequence | Parada | 001901 Pickup | 001902 Pickup |
|---------------|--------|---------------|---------------|
| 1-3 | Madrid → Leganés | 0 (permite) | 0 (permite) |
| 4-8 | Torrijos → Monfragüe | 0 (permite) | 1 **(NO permite)** |
| 9-12 | Cáceres → Badajoz | 0 (permite) | 0 (permite) |

**Interpretación:** Variante 2 restringe subidas en paradas intermedias (servicio expreso de Madrid a Badajoz con origen solo en Madrid).

### Variante 21 (001921)

**Trip ID:** `0019212026-03-06`  
**Service ID:** `2026-03-062026-10-14001921`  
**Horario:** 16:17 → 20:56 (11 paradas, turno tarde)  
**Calendar:** Lunes-Domingo (sin excepciones)

### Variante 41 (001941)

**Trip ID:** `0019412026-03-06`  
**Service ID:** `2026-03-062026-04-01001941`  
**Horario:** 18:20 → 23:01 (8 paradas, EXPRESS nocturno)  
**Excepciones:** Viernes y Sábados

---

## Trip IDs en Múltiples Días

**13,913 trip_ids (84%)** aparecen en capturas de múltiples días.

### Ejemplos

**Tren 13017** (servicio 2026-02-20):
- Capturas: 19 feb (23:23, 23:50), 20 feb (todas), 21 feb (todas), 22 feb (hasta 01:23)
- Total: ~60 capturas en 4 días
- Mismo trip_id para todo el servicio

**Tren 10172** (servicio 2026-03-01):
- Capturas: 01 mar (todas), 02 mar (hasta 03:41)
- Total: ~50 capturas en 2 días

**Trenes de larga duración** (ej: servicio 2026-02-27):
- Tren 13233, 13203, 15308, 15621, 15630
- Capturas: 28 feb (05:19) hasta 01 mar (03:59)
- Total: ~55 capturas en ~23 horas

---

## Top Variantes más Comunes

| Variante | Tren | Cantidad |
|----------|------|----------|
| 374371 | 03743 | 150 |
| 004373 | 00437 | 150 |
| 004371 | 00437 | 150 |
| 031632 | 03163 | 54 |
| 031631 | 03163 | 54 |
| 030831 | 03083 | 37 |
| 031633 | 03163 | 36 |

---

## Archivos Analizados

- `agency.txt` - 1 agencia (RENFE OPERADORA)
- `routes.txt` - ~145 rutas
- `stops.txt` - 801 estaciones
- `trips.txt` - 6,770 viajes
- `stop_times.txt` - 60,968 horarios
- `calendar.txt` - Calendarios por rango
- `calendar_dates.txt` - 53,621 excepciones

---

## Referencias

- [`guia-mapeo-gtfs-rt-estatico.md`](../steering/guia-mapeo-gtfs-rt-estatico.md) - Guía técnica completa
- [`investigacion-tren-08335-2026-03-06.md`](../investigacion-tren-08335-2026-03-06.md) - Detalle del caso 08335
