"""Procesa el GTFS estático de Renfe (descargado o desde un snapshot) y lo carga en la base."""

import argparse
import asyncio
import logging
from datetime import date
from pathlib import Path

from src.config import GTFS_DIR, load_env
from src.pipeline.gtfs_estatico import (
    cargar_gtfs_completo,
    cargar_gtfs_incremental,
    descargar_gtfs,
    extraer_gtfs,
)
from src.storage import Almacenamiento, DryRunStorage, SupabaseStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    """Función principal."""
    parser = argparse.ArgumentParser(
        description="Procesa el GTFS estático de Renfe (API o snapshot) y lo carga en la base"
    )
    parser.add_argument(
        "--snapshot",
        type=Path,
        help="ZIP local en vez de descargar de la API",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo descargar y procesar, sin escribir en la base",
    )
    parser.add_argument(
        "--gtfs-dir",
        type=Path,
        default=None,
        help="Directorio GTFS (por defecto, data/gtfs)",
    )
    parser.add_argument(
        "--mode",
        choices=("incremental", "completo"),
        default="incremental",
        help="Modo de carga: incremental (viajes de hoy en adelante) o completo",
    )
    parser.add_argument(
        "--fecha-inicio",
        type=date.fromisoformat,
        default=None,
        help="Primer día a cargar en modo incremental (YYYY-MM-DD; por defecto, hoy)",
    )
    parser.add_argument(
        "--dias-futuros",
        type=int,
        default=7,
        help="Días que se cargan en modo incremental a partir de la fecha de inicio",
    )
    args = parser.parse_args()
    load_env()

    gtfs_dir: Path = args.gtfs_dir or GTFS_DIR
    if args.snapshot:
        feed_dir = extraer_gtfs(args.snapshot, gtfs_dir)
    else:
        feed_dir = await descargar_gtfs(output_dir=gtfs_dir)

    storage: Almacenamiento = DryRunStorage() if args.dry_run else SupabaseStorage()
    if args.mode == "completo":
        rutas, viajes = cargar_gtfs_completo(feed_dir, storage)
    else:
        rutas, viajes = cargar_gtfs_incremental(
            feed_dir, storage, fecha_inicio=args.fecha_inicio, dias_futuros=args.dias_futuros
        )

    logger.info("Completado: %d rutas, %d viajes", rutas, viajes)
    if isinstance(storage, DryRunStorage):
        print(storage.resumen())


if __name__ == "__main__":
    asyncio.run(main())
