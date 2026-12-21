"""Script para procesar GTFS estático de Renfe (descargar o desde snapshot) e insertar en BD."""

import argparse
import asyncio
import logging
import os
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from src.config import DEFAULT_USER_AGENT, GTFS_DIR
from src.fetchers import FetcherError, GtfsStaticFetcher
from src.processors.gtfs_static import GtfsStaticLoader
from src.storage.supabase_client import DryRunStorage, SupabaseStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def save_gtfs(content: bytes, timestamp: datetime, output_dir: Path = GTFS_DIR) -> Path:
    """Guarda y extrae el GTFS estático."""
    output_dir.mkdir(parents=True, exist_ok=True)

    zip_path = output_dir / f"google_transit_{timestamp.strftime('%Y%m%d_%H%M%S')}.zip"
    zip_path.write_bytes(content)

    extract_dir = output_dir / "renfe_av_ld_md"
    extract_dir.mkdir(exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(extract_dir)

    logger.info("GTFS extraído en: %s", extract_dir)

    return extract_dir


def extract_gtfs_from_snapshot(zip_path: Path, output_dir: Path = GTFS_DIR) -> Path:
    """Extrae GTFS desde un snapshot local."""
    if not zip_path.exists():
        raise FileNotFoundError(f"Snapshot no encontrado: {zip_path}")

    logger.info("Extrayendo GTFS desde snapshot: %s", zip_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    extract_dir = output_dir / "renfe_av_ld_md"
    extract_dir.mkdir(exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        zip_ref.extractall(extract_dir)

    logger.info("GTFS extraído en: %s", extract_dir)
    return extract_dir


async def cargar_gtfs_incremental(
    gtfs_dir: Path,
    storage: SupabaseStorage,
    fecha_inicio: date | None = None,
    dias_futuros: int = 7,
) -> tuple[int, int]:
    """Carga incremental de viajes desde GTFS estático.

    Estrategia simplificada para Supabase:
    1. Cargar todos los viajes del GTFS
    2. Filtrar por rango de fechas [fecha_inicio, fecha_inicio+dias_futuros]
    3. Upsert rutas y viajes (Supabase maneja el conflicto)
    """
    if fecha_inicio is None:
        fecha_inicio = date.today()

    loader = GtfsStaticLoader(gtfs_dir)

    rutas = loader.cargar_rutas()
    viajes = loader.cargar_todos_los_viajes()

    logger.info(
        "Cargados %d rutas, %d viajes del GTFS",
        len(rutas),
        len(viajes),
    )

    fecha_fin = fecha_inicio + timedelta(days=dias_futuros)
    viajes_futuros = [v for v in viajes if fecha_inicio <= v.fecha <= fecha_fin]
    logger.info("Viajes en rango [%s, %s]: %d", fecha_inicio, fecha_fin, len(viajes_futuros))

    logger.info("Insertando %d rutas en Supabase...", len(rutas))
    count_rutas = storage.upsert_rutas(rutas)
    logger.info("Insertadas %d rutas", count_rutas)

    logger.info("Insertando %d viajes en Supabase...", len(viajes_futuros))
    count_viajes = storage.upsert_circulaciones(viajes_futuros)
    logger.info("Insertados %d viajes", count_viajes)

    return count_rutas, count_viajes


async def cargar_gtfs_completo(
    gtfs_dir: Path,
    storage: SupabaseStorage | DryRunStorage,
) -> tuple[int, int]:
    """Carga todos los datos GTFS en BD (modo compatibilidad).

    Este método carga TODOS los viajes del GTFS, no solo los futuros.
    Útil para carga inicial o cuando se quiere regenerar todo.
    """
    loader = GtfsStaticLoader(gtfs_dir)

    rutas = loader.cargar_rutas()
    viajes = loader.cargar_todos_los_viajes()

    logger.info("Cargados %d rutas, %d viajes", len(rutas), len(viajes))

    count_rutas = storage.upsert_rutas(rutas)
    logger.info("Insertadas %d rutas", count_rutas)

    count_viajes = storage.upsert_circulaciones(viajes)
    logger.info("Insertados %d viajes", count_viajes)

    return count_rutas, count_viajes


async def main() -> None:
    """Función principal."""
    parser = argparse.ArgumentParser(
        description="Procesa GTFS estático de Renfe (API o snapshot) e inserta en BD"
    )
    parser.add_argument(
        "--snapshot",
        type=str,
        help="Path a ZIP local en vez de descargar de API",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo descargar/procesar, sin insertar en BD",
    )
    parser.add_argument(
        "--gtfs-dir",
        type=str,
        default=None,
        help="Directorio GTFS (default: GTFS_DIR de config)",
    )
    parser.add_argument(
        "--mode",
        type=str,
        choices=["incremental", "completo"],
        default="incremental",
        help="Modo de carga: incremental (solo viajes futuros) o completo (todos)",
    )
    parser.add_argument(
        "--dias-futuros",
        type=int,
        default=7,
        help="Número de días futuros a cargar en modo incremental (default: 7)",
    )
    args = parser.parse_args()

    gtfs_dir = Path(args.gtfs_dir) if args.gtfs_dir else GTFS_DIR

    if args.snapshot:
        snapshot_path = Path(args.snapshot)
        extract_dir = extract_gtfs_from_snapshot(snapshot_path, gtfs_dir)
    else:
        try:
            async with GtfsStaticFetcher(user_agent=DEFAULT_USER_AGENT) as fetcher:
                result = await fetcher.fetch()
                logger.info("GTFS descargado de API: %s bytes", len(result.data))
                extract_dir = save_gtfs(result.data, result.timestamp, gtfs_dir)
        except FetcherError as e:
            logger.error("Error al descargar GTFS: %s", e)
            raise

    # Inicializar storage (Supabase o DryRun)
    storage: SupabaseStorage | DryRunStorage
    if args.dry_run:
        logger.info("Modo --dry-run: sin inserción en BD")
        storage = DryRunStorage()
    else:
        storage = SupabaseStorage()
        logger.info("Conectado a Supabase")

    try:
        if args.mode == "incremental":
            count_rutas, count_viajes = await cargar_gtfs_incremental(
                extract_dir, storage, dias_futuros=args.dias_futuros
            )
        else:
            count_rutas, count_viajes = await cargar_gtfs_completo(extract_dir, storage)

        logger.info(
            "Completado: %d rutas, %d viajes",
            count_rutas,
            count_viajes,
        )

        if isinstance(storage, DryRunStorage):
            storage.print_summary()
    except Exception as e:
        logger.error("Error procesando GTFS: %s", e)
        raise


if __name__ == "__main__":
    asyncio.run(main())
