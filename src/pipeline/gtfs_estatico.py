"""Descarga y carga del GTFS estático de Renfe."""

import logging
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from src.config import DEFAULT_USER_AGENT, GTFS_DIR, ZONA_HORARIA
from src.fetchers import GtfsStaticFetcher
from src.processors.gtfs_static import GtfsStaticLoader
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
    """Carga las rutas, las paradas y las circulaciones de hoy y los próximos días.

    Args:
        gtfs_dir: Directorio con los `.txt` del feed (o ZIP del feed).
        storage: Almacenamiento donde escribir.
        fecha_inicio: Primer día a cargar; por defecto, hoy en Madrid.
        dias_futuros: Días que se cargan a partir de `fecha_inicio`.

    Returns:
        Tupla `(rutas, circulaciones)` procesadas.
    """
    inicio = fecha_inicio or datetime.now(ZONA_HORARIA).date()
    return _cargar(GtfsStaticLoader(gtfs_dir), storage, inicio, inicio + timedelta(dias_futuros))


def cargar_gtfs_completo(gtfs_dir: Path, storage: Almacenamiento) -> tuple[int, int]:
    """Carga todas las rutas y las circulaciones de todos los días del feed.

    Returns:
        Tupla `(rutas, circulaciones)` procesadas.
    """
    loader = GtfsStaticLoader(gtfs_dir)
    return _cargar(loader, storage, *loader.rango_fechas())


def _cargar(
    loader: GtfsStaticLoader, storage: Almacenamiento, desde: date, hasta: date
) -> tuple[int, int]:
    """Carga rutas, paradas y las circulaciones entre dos fechas, ambas incluidas."""
    rutas = loader.cargar_rutas()
    paradas = loader.cargar_paradas()
    viajes = loader.cargar_viajes(desde, hasta)
    logger.info(
        "GTFS: %d rutas, %d paradas y %d circulaciones entre %s y %s",
        len(rutas),
        len(paradas),
        len(viajes),
        desde,
        hasta,
    )

    # Las circulaciones van al final: dependen de las rutas y de las paradas.
    total_rutas = storage.upsert_rutas(rutas)
    storage.upsert_paradas(paradas)
    return total_rutas, storage.cargar_circulaciones(viajes)


async def actualizar_gtfs(
    storage: Almacenamiento, *, dias_futuros: int = 7, output_dir: Path | None = None
) -> tuple[int, int]:
    """Descarga el GTFS y hace una carga incremental (tarea diaria del programador).

    Raises:
        FetcherError: Si hay error al obtener los datos.
    """
    gtfs_dir = await descargar_gtfs(output_dir=output_dir or GTFS_DIR)
    return cargar_gtfs_incremental(gtfs_dir, storage, dias_futuros=dias_futuros)
