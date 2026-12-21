"""Script para capturar avisos e incidencias de Renfe."""

import asyncio
import logging

from src.config import load_env
from src.pipeline.avisos import capturar_avisos

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    """Función principal."""
    load_env()
    snapshot = await capturar_avisos()
    logger.info("Avisos guardados: %s", snapshot)


if __name__ == "__main__":
    asyncio.run(main())
