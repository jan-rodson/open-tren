"""Análisis de patrones de trips y delays en GTFS-RT de Renfe."""

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


def _segundo_elemento(item: tuple[Any, Any]) -> Any:
    """Segundo elemento de una tupla (para ordenar por contador)."""
    return item[1]


def _longitud_del_segundo(item: tuple[Any, Any]) -> int:
    """Longitud del segundo elemento de una tupla (para ordenar por tamaño)."""
    return len(item[1])


# Directorio de datos
ARTIFACTS_DIR = Path(__file__).parent.parent / "data" / "artifacts" / "tiempo_real"

# Estructuras para análisis
trip_patterns = defaultdict(list)  # trip_id -> [(fecha_captura, delay, timestamp)]
trains_by_date = defaultdict(set)  # fecha -> set de trip_ids
delays_over_time = defaultdict(list)  # trip_id -> [(fecha_captura, delay)]
unique_trip_ids = set()
all_delays = []


def parse_trip_id(trip_id: str) -> dict[str, Any] | None:
    """Extrae información del trip_id de Renfe.

    Ejemplos:
    - 0833512026-03-05 -> tren: 08335, fecha_servicio: 2026-03-05
    - 08335 -> tren: 08335, sin fecha_servicio
    """
    # Patrón para trenes con fecha integrada
    match = re.match(r"^(\d+)(\d+)L?(\d{4}-\d{2}-\d{2})$", trip_id)
    if match:
        return {
            "tren": match.group(1),
            "linea": match.group(2),
            "fecha_servicio": match.group(3),
        }

    # Patrón simple: solo número de tren
    if re.match(r"^\d+$", trip_id):
        return {
            "tren": trip_id,
            "linea": None,
            "fecha_servicio": None,
        }

    return None


def process_json_file(json_path: Path) -> None:
    """Procesa un archivo JSON de GTFS-RT."""
    fecha_captura = json_path.parent.parent.name  # YYYY-MM-DD
    hora_captura = json_path.stem  # HH-MM-SS

    try:
        with open(json_path) as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error leyendo {json_path}: {e}")
        return

    entities = data.get("entity", [])

    for entity in entities:
        trip_update = entity.get("tripUpdate")
        if not trip_update:
            continue

        trip = trip_update.get("trip", {})
        if not trip:
            continue

        trip_id = trip.get("tripId")
        if not trip_id:
            continue

        delay = trip_update.get("delay", 0)
        schedule_relationship = trip.get("scheduleRelationship", "SCHEDULED")

        # Guardar información
        unique_trip_ids.add(trip_id)
        trains_by_date[fecha_captura].add(trip_id)
        all_delays.append(delay)

        # Parsear trip_id
        parsed = parse_trip_id(trip_id)
        if parsed:
            tren = parsed.get("tren")
            fecha_servicio = parsed.get("fecha_servicio")

            delays_over_time[tren].append(
                {
                    "fecha_captura": f"{fecha_captura} {hora_captura}",
                    "trip_id": trip_id,
                    "delay": delay,
                    "fecha_servicio": fecha_servicio,
                    "schedule_relationship": schedule_relationship,
                }
            )


def main() -> None:
    """Función principal de análisis."""
    print("Analizando artefactos de GTFS-RT...")

    # Procesar todos los archivos JSON
    json_files = list(ARTIFACTS_DIR.glob("**/*.json"))
    print(f"Encontrados {len(json_files)} archivos JSON")

    for json_file in json_files:
        process_json_file(json_file)

    # Estadísticas generales
    print("\n" + "=" * 60)
    print("ESTADÍSTICAS GENERALES")
    print("=" * 60)
    print(f"Trip_ids únicos: {len(unique_trip_ids)}")
    print(f"Fechas con datos: {len(trains_by_date)}")
    print(f"Total delays registrados: {len(all_delays)}")
    if all_delays:
        avg_delay = sum(all_delays) / len(all_delays)
        max_delay = max(all_delays)
        min_delay = min(all_delays)
        print(f"Delay promedio: {avg_delay:.1f}s ({avg_delay / 60:.1f} min)")
        print(f"Delay máximo: {max_delay}s ({max_delay / 60:.1f} min)")
        print(f"Delay mínimo: {min_delay}s ({min_delay / 60:.1f} min)")

    # Análisis de fechas de captura
    print("\n" + "=" * 60)
    print("FECHAS DE CAPTURA (últimos 10 días)")
    print("=" * 60)
    for fecha in sorted(trains_by_date.keys())[-10:]:
        print(f"  {fecha}: {len(trains_by_date[fecha])} trips únicos")

    # Análisis de patrones de trip_ids
    print("\n" + "=" * 60)
    print("PATRONES DE TRIP_IDS")
    print("=" * 60)

    trips_with_fecha = 0
    trips_without_fecha = 0
    fecha_servicios = defaultdict(int)

    for trip_id in unique_trip_ids:
        parsed = parse_trip_id(trip_id)
        if parsed:
            if parsed.get("fecha_servicio"):
                trips_with_fecha += 1
                fecha_servicios[parsed["fecha_servicio"]] += 1
            else:
                trips_without_fecha += 1

    print(f"  Trip_ids con fecha de servicio: {trips_with_fecha}")
    print(f"  Trip_ids sin fecha de servicio: {trips_without_fecha}")

    print("\n  Fechas de servicio más comunes (top 10):")
    for fecha, count in sorted(fecha_servicios.items(), key=_segundo_elemento, reverse=True)[:10]:
        print(f"    {fecha}: {count} trips")

    # Análisis del tren 08335
    print("\n" + "=" * 60)
    print("ANÁLISIS DEL TREN 08335")
    print("=" * 60)

    tren_08335_delays = delays_over_time.get("08335", [])
    print(f"  Total actualizaciones: {len(tren_08335_delays)}")

    if tren_08335_delays:
        # Agrupar por trip_id
        trips_por_id = defaultdict(list)
        for update in tren_08335_delays:
            trips_por_id[update["trip_id"]].append(update)

        print("\n  Trip_ids encontrados:")
        for trip_id, updates in sorted(trips_por_id.items()):
            print(f"    {trip_id}: {len(updates)} actualizaciones")
            print(f"      Fecha servicio: {updates[0]['fecha_servicio']}")
            print(
                f"      Rango fechas: {updates[0]['fecha_captura']} a {updates[-1]['fecha_captura']}"
            )
            print(f"      Delays: {[u['delay'] for u in updates[:5]]}...")

        # Mostrar delays por fecha de captura
        print("\n  Evolución de delays (últimas 10 actualizaciones):")
        for update in tren_08335_delays[-10:]:
            fecha = update["fecha_captura"]
            delay = update["delay"]
            trip_id = update["trip_id"]
            fecha_serv = update["fecha_servicio"]
            print(
                f"    {fecha} | delay={delay}s ({delay / 60:.1f}m) | trip_id={trip_id} | servicio={fecha_serv}"
            )

    # Buscar trenes que aparecen en múltiples días con el mismo trip_id
    print("\n" + "=" * 60)
    print("TRENES CON MISMO TRIP_ID EN MÚLTIPLES DÍAS")
    print("=" * 60)

    trip_id_por_fecha = defaultdict(set)  # trip_id -> set de fechas
    for fecha, trip_ids in trains_by_date.items():
        for trip_id in trip_ids:
            trip_id_por_fecha[trip_id].add(fecha)

    # Encontrar trip_ids que aparecen en 2 o más días
    multi_dia = {tid: fechas for tid, fechas in trip_id_por_fecha.items() if len(fechas) >= 2}
    print(f"  Trip_ids en múltiples días: {len(multi_dia)}")

    # Mostrar algunos ejemplos
    if multi_dia:
        print("\n  Ejemplos (top 10):")
        for trip_id, fechas in sorted(multi_dia.items(), key=_longitud_del_segundo, reverse=True)[
            :10
        ]:
            parsed = parse_trip_id(trip_id)
            tren = parsed.get("tren") if parsed else trip_id
            fecha_serv = parsed.get("fecha_servicio") if parsed else "N/A"
            print(f"    Tren {tren} | trip_id={trip_id} | servicio={fecha_serv}")
            print(f"      Fechas: {', '.join(sorted(fechas))}")

    print("\n" + "=" * 60)
    print("ANÁLISIS COMPLETADO")
    print("=" * 60)


if __name__ == "__main__":
    main()
