"""Script para cargar TODOS los datos históricos en BD."""

import asyncio
import json
import logging
from datetime import date, datetime
from pathlib import Path

from src.processors.gtfs_static import GtfsStaticLoader
from src.processors.gtfs_rt import GtfsRtLoader
from src.storage.database import Database
from src.storage.repositories import CirculacionRepository, RutaRepository

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Rutas de datos
DATA_DIR = Path("/home/javier/repos/open-tren/data")
GTFS_DIR = DATA_DIR / "gtfs"
RT_DIR = DATA_DIR / "rt"


async def cargar_gtfs_estatico(db: Database) -> tuple[int, int]:
    """Carga el GTFS estático más reciente en BD."""
    # Encontrar el ZIP más reciente
    gtfs_files = list(GTFS_DIR.glob("gtfs-static-*.zip"))
    if not gtfs_files:
        logger.error("No se encontraron archivos GTFS en %s", GTFS_DIR)
        return 0, 0

    # Ordenar por fecha en nombre (gtfs-static-YYYY-MM-DD.zip)
    gtfs_files.sort(key=lambda p: p.stem.replace("gtfs-static-", ""))
    latest_gtfs = gtfs_files[-1]

    logger.info("Cargando GTFS estático: %s", latest_gtfs)

    loader = GtfsStaticLoader(latest_gtfs)
    rutas = loader.cargar_rutas()
    viajes = loader.cargar_todos_los_viajes()

    logger.info("GTFS cargado: %d rutas, %d viajes", len(rutas), len(viajes))

    repo_rutas = RutaRepository(db)
    repo_circulaciones = CirculacionRepository(db)

    # Insertar rutas
    count_rutas = await repo_rutas.insertar_batch(rutas)
    logger.info("Insertadas %d rutas en BD", count_rutas)

    # Obtener trip_ids existentes
    existentes = await repo_circulaciones.obtener_trip_ids_existentes()
    logger.info("Ya existen %d viajes en BD", len(existentes))

    # Filtrar solo viajes nuevos
    viajes_nuevos = [v for v in viajes if v.trip_id not in existentes]
    logger.info("Viajes nuevos a insertar: %d", len(viajes_nuevos))

    # Insertar viajes nuevos
    insertados = await repo_circulaciones.insertar_nuevos_viajes(viajes_nuevos)
    logger.info("Insertados %d viajes nuevos en BD", insertados)

    return count_rutas, insertados


async def procesar_snapshot_rt(rt_path: Path, db: Database) -> int:
    """Procesa un snapshot GTFS-RT y actualiza delays en BD.

    La fecha del viaje se extrae del path del snapshot, no del trip_id.
    """
    # Extraer fecha del snapshot del path
    # Formato: data/rt/YYYY-MM-DD/HH-MM-SS.json
    fecha_str = rt_path.parent.name  # YYYY-MM-DD
    hora_str = rt_path.stem  # HH-MM-SS

    try:
        fecha_viaje = date.fromisoformat(fecha_str)
    except ValueError:
        logger.warning("No se pudo extraer fecha del path: %s", rt_path)
        fecha_viaje = None

    logger.debug("Procesando snapshot: %s %s", fecha_str, hora_str)

    # Cargar actualizaciones
    loader = GtfsRtLoader(rt_path)
    actualizaciones = loader.cargar_actualizaciones()

    if not actualizaciones:
        return 0

    # Actualizar delays en BD
    repo = CirculacionRepository(db)
    count = await repo.actualizar_batch_delays(actualizaciones)

    return count


async def cargar_todos_los_snapshots_rt(db: Database) -> int:
    """Procesa todos los snapshots GTFS-RT en data/rt/."""
    # Encontrar todos los archivos JSON
    json_files = list(RT_DIR.glob("**/*.json"))
    logger.info("Encontrados %d snapshots GTFS-RT", len(json_files))

    if not json_files:
        logger.warning("No se encontraron snapshots en %s", RT_DIR)
        return 0

    # Ordenar por fecha/hora
    json_files.sort()

    total_actualizaciones = 0
    total_archivos = len(json_files)

    for i, rt_path in enumerate(json_files, 1):
        if i % 50 == 0 or i == 1:
            logger.info("Procesando [%d/%d]: %s", i, total_archivos, rt_path)

        try:
            count = await procesar_snapshot_rt(rt_path, db)
            total_actualizaciones += count
        except Exception as e:
            logger.error("Error procesando %s: %s", rt_path, e)
            continue

    logger.info(
        "Completado: %d archivos procesados, %d actualizaciones totales",
        total_archivos,
        total_actualizaciones,
    )

    return total_actualizaciones


async def main():
    """Función principal."""
    import argparse

    parser = argparse.ArgumentParser(description="Carga todos los datos históricos en BD")
    parser.add_argument(
        "--solo-gtfs", action="store_true", help="Solo cargar GTFS estático, no snapshots RT"
    )
    parser.add_argument(
        "--solo-rt", action="store_true", help="Solo cargar snapshots RT, no GTFS estático"
    )
    args = parser.parse_args()

    # Verificar DATABASE_URL
    db = Database()
    if not db.database_url:
        logger.error("ERROR: DATABASE_URL no configurada")
        logger.error("Exporta: export DATABASE_URL='postgresql://...'")
        return

    logger.info("Conectando a BD...")
    await db.conectar()

    try:
        if not args.solo_rt:
            logger.info("=" * 60)
            logger.info("CARGANDO GTFS ESTÁTICO")
            logger.info("=" * 60)
            rutas, viajes = await cargar_gtfs_estatico(db)
            logger.info("GTFS estático: %d rutas, %d viajes insertados", rutas, viajes)

        if not args.solo_gtfs:
            logger.info("=" * 60)
            logger.info("CARGANDO SNAPSHOTS GTFS-RT")
            logger.info("=" * 60)
            actualizaciones = await cargar_todos_los_snapshots_rt(db)
            logger.info("GTFS-RT: %d actualizaciones de delays", actualizaciones)

        logger.info("=" * 60)
        logger.info("CARGA COMPLETADA")
        logger.info("=" * 60)

    finally:
        await db.desconectar()


if __name__ == "__main__":
    asyncio.run(main())
