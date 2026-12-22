"""Importa en la base capturas del GTFS-RT guardadas en disco.

    uv run python scripts/importar_capturas.py data/rt --gtfs data/gtfs/google_transit_2026*.zip

Las capturas se reconocen por su ruta, `YYYY-MM-DD/HH-MM-SS.json` (UTC). Con `--gtfs` se carga antes
la programación de esos días, eligiendo para cada uno el GTFS que estaba publicado entonces. Sin él
se usa la que ya haya en la base.
"""

import argparse
import logging
from datetime import date
from pathlib import Path

from src.config import load_env
from src.pipeline.recuperacion import buscar_capturas, cargar_programacion, importar_capturas
from src.storage import Almacenamiento, DryRunStorage, SupabaseStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def main() -> None:
    """Función principal."""
    parser = argparse.ArgumentParser(
        description="Importa en la base capturas del GTFS-RT guardadas en disco"
    )
    parser.add_argument("directorios", type=Path, nargs="+", help="Directorios con capturas")
    parser.add_argument(
        "--gtfs", type=Path, nargs="+", default=[], help="ZIP con la fecha en el nombre"
    )
    parser.add_argument("--desde", type=date.fromisoformat, help="Primer día (YYYY-MM-DD, UTC)")
    parser.add_argument("--dry-run", action="store_true", help="No escribir en la base")
    args = parser.parse_args()
    load_env()
    # Son miles de peticiones: una línea por cada una no dice nada.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("src.processors.gtfs_rt").setLevel(logging.WARNING)
    logging.getLogger("src.pipeline.tiempo_real").setLevel(logging.WARNING)

    capturas = buscar_capturas(args.directorios, args.desde)
    if not capturas:
        parser.error("no hay capturas en esos directorios")
    logger.info(
        "%d capturas entre %s y %s", len(capturas), capturas[0].instante, capturas[-1].instante
    )

    storage: Almacenamiento = DryRunStorage() if args.dry_run else SupabaseStorage()
    if args.gtfs:
        cargar_programacion(capturas, args.gtfs, storage)
    logger.info("Completado: %d capturas aplicadas", importar_capturas(capturas, storage))


if __name__ == "__main__":
    main()
