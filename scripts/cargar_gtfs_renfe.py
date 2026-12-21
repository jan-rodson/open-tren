#!/usr/bin/env python3
"""Script para cargar múltiples GTFS estáticos desde ../data/renfe/."""

import asyncio
import logging
import zipfile
from datetime import date
from pathlib import Path

import asyncpg

# Configuración
DATABASE_URL = "postgresql://opentren:opentren@localhost:5432/opentren"
RENFE_DIR = Path("../data/renfe")
EXTRACT_DIR = Path("/tmp/gtfs_renfe_processing")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def extract_gtfs(zip_path: Path, extract_to: Path) -> Path:
    """Extrae un archivo GTFS zip."""
    extract_to.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(extract_to)
    return extract_to


def parse_date_from_filename(filename: str) -> date:
    """Extrae fecha del nombre de archivo (formato: YYYYMMDD_HHMMSS_RENFE_AVLD)."""
    date_str = filename[:8]  # Primeros 8 caracteres: YYYYMMDD
    return date(int(date_str[:4]), int(date_str[4:6]), int(date_str[6:8]))


async def load_gtfs_to_db(gtfs_dir: Path, db: asyncpg.Connection, gtfs_date: date) -> int:
    """Carga viajes desde un GTFS estático a la BD."""
    trips_file = gtfs_dir / "trips.txt"
    calendar_file = gtfs_dir / "calendar.txt"
    calendar_dates_file = gtfs_dir / "calendar_dates.txt"
    stop_times_file = gtfs_dir / "stop_times.txt"

    if not trips_file.exists():
        logger.warning(f"No se encontró trips.txt en {gtfs_dir}")
        return 0

    viajes_cargados = 0

    # Leer trips
    import csv

    trips_data = {}
    with open(trips_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            trip_id = row["trip_id"]
            trips_data[trip_id] = {
                "route_id": row["route_id"],
                "service_id": row["service_id"],
                "trip_short_name": row.get("trip_short_name", ""),
            }

    # Leer calendar para saber qué días opera cada servicio
    service_days = {}
    if calendar_file.exists():
        with open(calendar_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                service_id = row["service_id"]
                start_date = row["start_date"]
                end_date = row["end_date"]
                days = [
                    int(row.get("monday", 0)),
                    int(row.get("tuesday", 0)),
                    int(row.get("wednesday", 0)),
                    int(row.get("thursday", 0)),
                    int(row.get("friday", 0)),
                    int(row.get("saturday", 0)),
                    int(row.get("sunday", 0)),
                ]
                service_days[service_id] = {
                    "start": date(int(start_date[:4]), int(start_date[4:6]), int(start_date[6:8])),
                    "end": date(int(end_date[:4]), int(end_date[4:6]), int(end_date[6:8])),
                    "days": days,
                }

    # Leer horarios de stop_times
    trip_times = {}
    if stop_times_file.exists():
        with open(stop_times_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                trip_id = row["trip_id"]
                stop_sequence = int(row.get("stop_sequence", 0))
                if trip_id not in trip_times:
                    trip_times[trip_id] = {"first": None, "last": None, "max_seq": -1}

                if trip_times[trip_id]["first"] is None or stop_sequence == 1:
                    trip_times[trip_id]["first"] = row["departure_time"]

                if stop_sequence > trip_times[trip_id]["max_seq"]:
                    trip_times[trip_id]["max_seq"] = stop_sequence
                    trip_times[trip_id]["last"] = row["arrival_time"]

    # Generar viajes para el rango de fechas del GTFS
    viajes_a_insertar = []

    for trip_id, trip_info in trips_data.items():
        service_id = trip_info["service_id"]
        if service_id not in service_days:
            continue

        serv = service_days[service_id]
        start = serv["start"]
        end = serv["end"]

        # Generar fechas para este servicio
        current = start
        while current <= end:
            day_idx = current.weekday()  # 0=lunes, 6=domingo
            if serv["days"][day_idx] == 1:
                # Este día opera
                times = trip_times.get(trip_id, {})
                hora_salida = times.get("first", "00:00:00")
                hora_llegada = times.get("last", "00:00:00")

                # Crear trip_id único con fecha
                trip_id_con_fecha = (
                    f"{trip_info['trip_short_name'] or trip_id}{current.strftime('%Y-%m-%d')}"
                )

                viajes_a_insertar.append(
                    {
                        "trip_id": trip_id_con_fecha,
                        "codigo_tren": trip_info["trip_short_name"] or trip_id[:6],
                        "fecha": current,
                        "route_id": trip_info["route_id"],
                        "hora_salida": hora_salida,
                        "hora_llegada": hora_llegada,
                    }
                )

            current += __import__("datetime").timedelta(days=1)

    # Insertar en BD
    if viajes_a_insertar:
        query = """
            INSERT INTO circulaciones (
                trip_id, codigo_tren, fecha, route_id,
                hora_salida, hora_llegada, delay_segundos, cancelado
            ) VALUES ($1, $2, $3, $4, $5, $6, 0, FALSE)
            ON CONFLICT (trip_id) DO NOTHING
        """

        valores = [
            (
                v["trip_id"],
                v["codigo_tren"],
                v["fecha"],
                v["route_id"],
                v["hora_salida"],
                v["hora_llegada"],
            )
            for v in viajes_a_insertar
        ]

        await db.executemany(query, valores)
        viajes_cargados = len(viajes_a_insertar)

    return viajes_cargados


async def main():
    """Carga todos los GTFS desde ../data/renfe/."""
    logger.info("Iniciando carga de GTFS estáticos desde ../data/renfe/")

    # Encontrar todos los archivos zip
    gtfs_zips = sorted(RENFE_DIR.glob("*_RENFE_AVLD.zip"))
    logger.info(f"Encontrados {len(gtfs_zips)} archivos GTFS")

    # Conectar a BD
    conn = await asyncpg.connect(DATABASE_URL)

    total_viajes = 0

    try:
        for zip_path in gtfs_zips:
            gtfs_date = parse_date_from_filename(zip_path.name)
            logger.info(f"Procesando {zip_path.name} (fecha: {gtfs_date})")

            # Extraer
            extract_path = EXTRACT_DIR / zip_path.stem
            extract_gtfs(zip_path, extract_path)

            # Cargar
            viajes = await load_gtfs_to_db(extract_path, conn, gtfs_date)
            total_viajes += viajes
            logger.info(f"  → {viajes} viajes cargados")

    finally:
        await conn.close()
        logger.info(f"Total de viajes cargados: {total_viajes}")


if __name__ == "__main__":
    asyncio.run(main())
