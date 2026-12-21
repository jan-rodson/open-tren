"""Descarga y carga del GTFS estático de Renfe."""

import logging
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from src.config import DEFAULT_USER_AGENT, GTFS_DIR
from src.fetchers import GtfsStaticFetcher
from src.processors.gtfs_static import GtfsStaticLoader, viajes_en_rango
from src.storage import Almacenamiento

logger = logging.getLogger(__name__)

#: Nombre del directorio donde se extrae el feed dentro de `data/gtfs`.
DIRECTORIO_EXTRACCION = "renfe_av_ld_md"


async def descargar_gtfs(*, output_dir: Path = GTFS_DIR) -> Path:
    """Descarga el ZIP del GTFS, lo guarda y lo extrae.

    Args:
        output_dir: Directorio donde se guarda el ZIP y la extracción.

    Returns:
        Directorio con los `.txt` del feed.

    Raises:
        FetcherError: Si hay error al obtener los datos.
    """
    async with GtfsStaticFetcher(user_agent=DEFAULT_USER_AGENT) as fetcher:
        resultado = await fetcher.fetch()

    logger.info("GTFS descargado de %s", resultado.url)
    return guardar_gtfs(resultado.data, resultado.timestamp, output_dir)


def guardar_gtfs(contenido: bytes, timestamp: datetime, output_dir: Path = GTFS_DIR) -> Path:
    """Guarda el ZIP del feed con fecha y hora en el nombre y lo extrae.

    Args:
        contenido: Bytes del ZIP.
        timestamp: Instante de la descarga.
        output_dir: Directorio destino.

    Returns:
        Directorio con los `.txt` del feed.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    zip_path = output_dir / f"google_transit_{timestamp:%Y%m%d_%H%M%S}.zip"
    zip_path.write_bytes(contenido)
    return extraer_gtfs(zip_path, output_dir)


def extraer_gtfs(zip_path: Path, output_dir: Path = GTFS_DIR) -> Path:
    """Extrae un ZIP del feed descargado previamente.

    Args:
        zip_path: Ruta al ZIP.
        output_dir: Directorio destino.

    Returns:
        Directorio con los `.txt` del feed.

    Raises:
        FileNotFoundError: Si el ZIP no existe.
    """
    if not zip_path.exists():
        raise FileNotFoundError(f"Snapshot de GTFS no encontrado: {zip_path}")

    extract_dir = output_dir / DIRECTORIO_EXTRACCION
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zip_ref:
        zip_ref.extractall(extract_dir)

    logger.info("GTFS extraído en %s", extract_dir)
    return extract_dir


def cargar_gtfs_incremental(
    gtfs_dir: Path,
    storage: Almacenamiento,
    *,
    fecha_inicio: date | None = None,
    dias_futuros: int = 7,
) -> tuple[int, int]:
    """Carga las rutas y los viajes desde hoy hasta `dias_futuros` días después.

    Args:
        gtfs_dir: Directorio con los `.txt` del feed (o ZIP del feed).
        storage: Almacenamiento donde escribir.
        fecha_inicio: Primer día a cargar; por defecto hoy.
        dias_futuros: Días que se cargan a partir de `fecha_inicio`.

    Returns:
        Tupla `(rutas, viajes)` procesados.
    """
    inicio = fecha_inicio or date.today()
    loader = GtfsStaticLoader(gtfs_dir)

    rutas = loader.cargar_rutas()
    viajes = viajes_en_rango(loader.cargar_viajes(), inicio, inicio + timedelta(days=dias_futuros))
    logger.info(
        "GTFS: %d rutas y %d viajes entre %s y %s",
        len(rutas),
        len(viajes),
        inicio,
        inicio + timedelta(days=dias_futuros),
    )

    total_rutas = storage.upsert_rutas(rutas)
    total_viajes = storage.upsert_circulaciones(viajes)
    return total_rutas, total_viajes


def cargar_gtfs_completo(gtfs_dir: Path, storage: Almacenamiento) -> tuple[int, int]:
    """Carga todas las rutas y todos los viajes del feed.

    Returns:
        Tupla `(rutas, viajes)` procesados.
    """
    loader = GtfsStaticLoader(gtfs_dir)

    rutas = loader.cargar_rutas()
    viajes = loader.cargar_viajes()
    logger.info("GTFS: %d rutas y %d viajes", len(rutas), len(viajes))

    total_rutas = storage.upsert_rutas(rutas)
    total_viajes = storage.upsert_circulaciones(viajes)
    return total_rutas, total_viajes


async def actualizar_gtfs(
    storage: Almacenamiento, *, dias_futuros: int = 7, output_dir: Path = GTFS_DIR
) -> tuple[int, int]:
    """Descarga el GTFS y hace una carga incremental (tarea diaria del programador).

    Raises:
        FetcherError: Si hay error al obtener los datos.
    """
    gtfs_dir = await descargar_gtfs(output_dir=output_dir)
    return cargar_gtfs_incremental(gtfs_dir, storage, dias_futuros=dias_futuros)
