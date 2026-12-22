"""Captura de las posiciones de los trenes."""

import logging

from src.config import DEFAULT_USER_AGENT, POSICIONES_URL
from src.fetchers import GtfsRtFetcher
from src.processors.posiciones import parsear_posiciones
from src.storage import Almacenamiento

logger = logging.getLogger(__name__)


async def capturar_posiciones(storage: Almacenamiento | None) -> int:
    """Descarga las posiciones y sustituye las anteriores.

    Args:
        storage: Almacenamiento donde escribir; con `None` no se toca la base.

    Returns:
        Número de vehículos en circulación.

    Raises:
        FetcherError: Si hay error al obtener los datos.
    """
    async with GtfsRtFetcher(user_agent=DEFAULT_USER_AGENT, url=POSICIONES_URL) as fetcher:
        resultado = await fetcher.fetch()

    posiciones = parsear_posiciones(resultado.data)
    if storage is None:
        return len({p.vehiculo_id for p in posiciones})

    # Con el feed vacío (de madrugada puede ser normal) se borran las posiciones que quedaran.
    vehiculos = storage.actualizar_posiciones(posiciones, resultado.timestamp)
    logger.info("Posiciones: %d vehículos en circulación", vehiculos)
    return vehiculos
