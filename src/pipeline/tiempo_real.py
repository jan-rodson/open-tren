"""Captura del feed GTFS-RT de Renfe y actualización de retrasos."""

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import DEFAULT_USER_AGENT, RAW_DATA_DIR
from src.fetchers import GtfsRtFetcher
from src.processors.gtfs_rt import GtfsRtLoader, filtrar_vigentes, trip_ids_presentes
from src.storage import Almacenamiento, save_snapshot

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ResultadoTiempoReal:
    """Resultado de una captura de tiempo real."""

    #: Instante de la captura.
    timestamp: datetime
    #: Snapshot guardado, o `None` si no se guardó.
    snapshot: Path | None
    #: Actualizaciones que trae el feed.
    total: int
    #: Actualizaciones de servicios que pueden seguir en curso.
    vigentes: int
    #: Viajes modificados en la base (retraso o cancelación).
    actualizados: int
    #: Retrasos puestos a cero tras faltar el viaje del feed dos capturas seguidas.
    reiniciados: int = 0


async def descargar_tiempo_real() -> tuple[dict[str, Any], datetime]:
    """Descarga el feed GTFS-RT de Renfe.

    Returns:
        Tupla `(feed, timestamp)`.

    Raises:
        FetcherError: Si hay error al obtener los datos.
    """
    async with GtfsRtFetcher(user_agent=DEFAULT_USER_AGENT) as fetcher:
        resultado = await fetcher.fetch()

    logger.info("GTFS-RT descargado de %s", resultado.url)
    return resultado.data, resultado.timestamp


def procesar_tiempo_real(
    datos: dict[str, Any],
    timestamp: datetime,
    storage: Almacenamiento | None,
    *,
    guardar_snapshot: bool = True,
    reiniciar_ausentes: bool = True,
    base_path: Path = RAW_DATA_DIR,
) -> ResultadoTiempoReal:
    """Guarda el feed, descarta los servicios finalizados y actualiza los retrasos.

    Args:
        datos: Feed GTFS-RT ya parseado a diccionario.
        timestamp: Instante de la captura, con zona horaria.
        storage: Almacenamiento donde escribir; con `None` no se toca la base.
        guardar_snapshot: Si se guarda una copia del feed en `base_path`.
        reiniciar_ausentes: Si se tienen en cuenta los viajes que faltan del feed (ver
            `reiniciar_ausentes` del almacenamiento). Debe ser False al reprocesar un snapshot antiguo, que
            borraría retrasos posteriores a él.
        base_path: Directorio base de los snapshots.

    Returns:
        Resultado con los contadores de la captura.
    """
    snapshot: Path | None = None
    if guardar_snapshot:
        snapshot = save_snapshot(datos, timestamp, "tiempo_real", base_path)
        logger.info("Snapshot guardado en %s", snapshot)

    actualizaciones = GtfsRtLoader.parsear_feed(datos)
    vigentes, obsoletas = filtrar_vigentes(actualizaciones, timestamp)

    actualizados = storage.update_delays(vigentes) if storage is not None else 0
    if storage is None:
        logger.info("Modo dry-run: no se escribe en la base")

    # Un feed sin ningún viaje es un fallo de Renfe, no una red entera puntual.
    presentes = trip_ids_presentes(datos)
    reiniciados = 0
    if storage is not None and reiniciar_ausentes and presentes:
        reiniciados = storage.reiniciar_ausentes(presentes, timestamp)

    logger.info(
        "Tiempo real: %d actualizaciones, %d obsoletas descartadas, %d viajes modificados, "
        "%d retrasos reiniciados por ausencia",
        len(vigentes),
        len(obsoletas),
        actualizados,
        reiniciados,
    )
    return ResultadoTiempoReal(
        timestamp=timestamp,
        snapshot=snapshot,
        total=len(actualizaciones),
        vigentes=len(vigentes),
        actualizados=actualizados,
        reiniciados=reiniciados,
    )


async def capturar_tiempo_real(
    storage: Almacenamiento | None, *, guardar_snapshot: bool = True
) -> ResultadoTiempoReal:
    """Descarga el feed y lo procesa (ver `procesar_tiempo_real`).

    Raises:
        FetcherError: Si hay error al obtener los datos.
    """
    datos, timestamp = await descargar_tiempo_real()
    return procesar_tiempo_real(datos, timestamp, storage, guardar_snapshot=guardar_snapshot)
