"""Captura de los avisos e incidencias de Renfe."""

import logging
from pathlib import Path

from src.config import DEFAULT_USER_AGENT, RAW_DATA_DIR
from src.fetchers import AvisosFetcher
from src.storage import save_snapshot

logger = logging.getLogger(__name__)


async def capturar_avisos(*, base_path: Path | None = None) -> Path:
    """Descarga los avisos de Renfe y guarda un snapshot.

    Args:
        base_path: Directorio base de los snapshots. Por defecto, `RAW_DATA_DIR`.

    Returns:
        Path del snapshot guardado.

    Raises:
        FetcherError: Si hay error al obtener los datos.
    """
    async with AvisosFetcher(user_agent=DEFAULT_USER_AGENT) as fetcher:
        resultado = await fetcher.fetch()

    snapshot = save_snapshot(
        resultado.data, resultado.timestamp, "avisos", base_path or RAW_DATA_DIR
    )
    logger.info("Avisos guardados en %s", snapshot)
    return snapshot
