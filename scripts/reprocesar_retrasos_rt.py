#!/usr/bin/env python3
"""Script para re-procesar todos los GTFS-RT y actualizar retrasos en la BD."""

import json
import asyncio
import asyncpg
from pathlib import Path
from collections import defaultdict
from datetime import datetime, date
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATABASE_URL = "postgresql://opentren:opentren@localhost:5432/opentren"
DATA_RT_PATH = Path("/home/javier/repos/open-tren/data/rt")


def extraer_retrasos_desde_gtfs_rt(rt_path: Path) -> dict[str, int]:
    """Extrae trip_ids y sus retrasos de un archivo GTFS-RT."""
    retrasos = {}

    try:
        with open(rt_path, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        logger.warning(f"Error leyendo {rt_path}: {e}")
        return retrasos

    entidades = data.get("entity", [])
    for entidad in entidades:
        trip_update = entidad.get("tripUpdate")
        if not trip_update:
            continue

        trip = trip_update.get("trip", {})
        trip_id = trip.get("tripId")

        if not trip_id:
            continue

        # Solo procesar si está programado (no cancelado)
        schedule_relationship = trip.get("scheduleRelationship", "SCHEDULED")
        if schedule_relationship != "SCHEDULED":
            continue

        delay = trip_update.get("delay", 0)
        if delay is not None and delay > 0:
            retrasos[trip_id] = delay

    return retrasos


async def main():
    logger.info("=" * 60)
    logger.info("RE-PROCESANDO GTFS-RT PARA ACTUALIZAR RETRASOS")
    logger.info("=" * 60)

    # 1. Buscar todos los archivos GTFS-RT en el rango 28-feb a 07-mar
    archivos_gtfs_rt = []
    for fecha_dir in DATA_RT_PATH.glob("2026-02-2*"):
        if fecha_dir.is_dir():
            archivos_gtfs_rt.extend(fecha_dir.glob("*.json"))
    for fecha_dir in DATA_RT_PATH.glob("2026-03-0*"):
        if fecha_dir.is_dir():
            archivos_gtfs_rt.extend(fecha_dir.glob("*.json"))

    archivos_gtfs_rt = sorted(archivos_gtfs_rt)
    logger.info(f"Total de archivos GTFS-RT encontrados: {len(archivos_gtfs_rt)}")

    # 2. Extraer todos los retrasos (mantener el máximo por trip_id)
    logger.info("\nExtrayendo retrasos de todos los archivos...")
    todos_retrasos = defaultdict(list)  # trip_id -> lista de retrasos

    for i, archivo in enumerate(archivos_gtfs_rt, 1):
        if i % 100 == 0:
            logger.info(f"  Procesados {i}/{len(archivos_gtfs_rt)} archivos...")

        retrasos = extraer_retrasos_desde_gtfs_rt(archivo)
        for trip_id, delay in retrasos.items():
            todos_retrasos[trip_id].append(delay)

    # Tomar el retraso máximo para cada trip_id
    retrasos_finales = {trip_id: max(delays) for trip_id, delays in todos_retrasos.items()}

    logger.info(f"\nTotal de trip_ids con retrasos: {len(retrasos_finales)}")

    # 3. Conectar a BD y actualizar
    logger.info("\n" + "=" * 60)
    logger.info("ACTUALIZANDO BASE DE DATOS")
    logger.info("=" * 60)

    conn = await asyncpg.connect(DATABASE_URL)
    try:
        total_actualizados = 0
        batch_size = 1000
        items = list(retrasos_finales.items())

        for i in range(0, len(items), batch_size):
            batch = items[i : i + batch_size]

            # Actualizar en batch
            query = """
                UPDATE circulaciones 
                SET delay_segundos = $1, updated_at = NOW()
                WHERE trip_id = $2
            """

            for trip_id, delay in batch:
                result = await conn.execute(query, delay, trip_id)
                # Extraer número de filas actualizadas
                try:
                    filas = int(result.split()[1])
                    total_actualizados += filas
                except:
                    pass

            if (i // batch_size) % 10 == 0:
                logger.info(
                    f"  Procesados {min(i + batch_size, len(items))}/{len(items)} viajes..."
                )

        logger.info(f"\nTotal de viajes actualizados con retrasos: {total_actualizados}")

        # 4. Verificar resultado
        row = await conn.fetchrow("SELECT COUNT(*) FROM circulaciones WHERE delay_segundos > 0")
        logger.info(f"Total en BD con delay > 0: {row[0]}")

        # Por día
        rows = await conn.fetch("""
            SELECT 
                fecha,
                COUNT(*) as total,
                COUNT(CASE WHEN delay_segundos > 0 THEN 1 END) as con_retraso
            FROM circulaciones 
            GROUP BY fecha
            ORDER BY fecha
        """)

        logger.info("\nRetrasos por día después de actualizar:")
        for row in rows:
            pct = (row[2] / row[1] * 100) if row[1] > 0 else 0
            logger.info(f"  {row[0]}: {row[2]}/{row[1]} ({pct:.1f}%)")

    finally:
        await conn.close()
        logger.info("\nConexión cerrada")


if __name__ == "__main__":
    asyncio.run(main())
