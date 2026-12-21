"""Procesa el GTFS-RT de Renfe (de la API o de un snapshot) y actualiza los retrasos."""

import argparse
import asyncio
import json
import logging
from datetime import UTC, datetime
from pathlib import Path

from src.config import load_env
from src.pipeline.tiempo_real import descargar_tiempo_real, procesar_tiempo_real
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
        description="Procesa el GTFS-RT de Renfe (API o snapshot) y actualiza los retrasos"
    )
    parser.add_argument(
        "--snapshot",
        type=Path,
        help="JSON local en vez de descargar de la API",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Solo procesar, sin escribir en la base",
    )
    args = parser.parse_args()
    load_env()

    if args.snapshot:
        if not args.snapshot.exists():
            raise FileNotFoundError(f"Snapshot no encontrado: {args.snapshot}")
        # El mtime del snapshot es el instante de la captura.
        datos = json.loads(args.snapshot.read_text(encoding="utf-8"))
        timestamp = datetime.fromtimestamp(args.snapshot.stat().st_mtime, tz=UTC)
        logger.info("Leído snapshot: %s", args.snapshot)
    else:
        datos, timestamp = await descargar_tiempo_real()

    storage: Almacenamiento = DryRunStorage() if args.dry_run else SupabaseStorage()
    resultado = procesar_tiempo_real(
        datos,
        timestamp,
        storage,
        guardar_snapshot=args.snapshot is None,
        reiniciar_ausentes=args.snapshot is None,
    )

    logger.info(
        "Completado: %d actualizaciones vigentes, %d retrasos modificados",
        resultado.vigentes,
        resultado.actualizados,
    )
    if isinstance(storage, DryRunStorage):
        print(storage.resumen())


if __name__ == "__main__":
    asyncio.run(main())
