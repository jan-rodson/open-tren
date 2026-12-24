"""Qué se descarga de Renfe y qué se hace con ello."""

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from src.config import (
    AVISOS_URL,
    GTFS_DIR,
    GTFS_RT_URL,
    GTFS_STATIC_URL,
    POSICIONES_URL,
    RAW_DATA_DIR,
    ZONA_HORARIA,
)
from src.descargas import descargar
from src.processors.gtfs_rt import parsear_posiciones, parsear_retrasos
from src.processors.gtfs_static import leer_gtfs
from src.storage.almacen import Almacen

logger = logging.getLogger(__name__)

#: Días de programación que se cargan a partir de hoy.
DIAS_FUTUROS = 7


def _guardar_copia(contenido: bytes, instante: datetime, carpeta: Path) -> None:
    """Guarda lo descargado, tal cual, en `carpeta/YYYY-MM-DD/HH-MM-SS.json` (hora UTC)."""
    archivo = carpeta / f"{instante:%Y-%m-%d}" / f"{instante:%H-%M-%S}.json"
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_bytes(contenido)


def capturar_retrasos(almacen: Almacen, *, guardar_copia: bool) -> None:
    """Descarga los retrasos y los aplica en la base."""
    respuesta = descargar(GTFS_RT_URL)
    instante = datetime.now(UTC)
    if guardar_copia:
        _guardar_copia(respuesta.content, instante, RAW_DATA_DIR / "tiempo_real")
    aplicar_retrasos(respuesta.json(), instante, almacen)


def aplicar_retrasos(feed: dict[str, Any], instante: datetime, almacen: Almacen) -> None:
    """Aplica en la base un feed de retrasos, recién descargado o de una captura antigua.

    El feed no dice de qué día es cada tren: lo decide la base, que conoce los horarios, a partir
    del instante de la captura.

    Args:
        feed: Feed ya convertido de JSON.
        instante: Momento de la captura, con zona horaria.
        almacen: Base donde se escribe.
    """
    trenes = parsear_retrasos(feed)
    if not trenes:
        # Es un fallo de Renfe, no una red entera puntual: no se pone a cero ningún retraso.
        logger.warning("El feed de retrasos no trae ningún tren")
        return
    # Un retraso que no se sabe no es un 0.
    con_novedad = [t for t in trenes if t.cancelado or t.delay_segundos is not None]
    cambiados = almacen.actualizar_retrasos(con_novedad, instante)
    a_cero = almacen.reiniciar_ausentes({tren.codigo_tren for tren in trenes}, instante)
    logger.info("Retrasos: %d trenes, %d cambios, %d a cero", len(trenes), cambiados, a_cero)


def capturar_posiciones(almacen: Almacen) -> None:
    """Descarga las posiciones y sustituye las anteriores.

    Con el feed vacío, que de madrugada puede ser normal, se borran las que quedaran.
    """
    posiciones = parsear_posiciones(descargar(POSICIONES_URL).json())
    vehiculos = almacen.actualizar_posiciones(posiciones, datetime.now(UTC))
    logger.info("Posiciones: %d vehículos", vehiculos)


def capturar_avisos() -> None:
    """Descarga los avisos de Renfe y guarda una copia."""
    respuesta = descargar(AVISOS_URL)
    _guardar_copia(respuesta.content, datetime.now(UTC), RAW_DATA_DIR / "avisos")


def capturar_gtfs(almacen: Almacen) -> None:
    """Descarga el GTFS, guarda el ZIP y carga la programación de hoy y los próximos días."""
    respuesta = descargar(GTFS_STATIC_URL, segundos=60)
    GTFS_DIR.mkdir(parents=True, exist_ok=True)
    archivo = GTFS_DIR / f"google_transit_{datetime.now(UTC):%Y%m%d_%H%M%S}.zip"
    archivo.write_bytes(respuesta.content)

    hoy = datetime.now(ZONA_HORARIA).date()
    gtfs = leer_gtfs(archivo, hoy, hoy + timedelta(days=DIAS_FUTUROS))
    almacen.cargar_gtfs(gtfs)
    logger.info("GTFS: %d rutas y %d viajes", len(gtfs.rutas), len(gtfs.viajes))
