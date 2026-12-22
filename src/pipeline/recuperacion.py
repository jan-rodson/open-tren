"""Importación de capturas antiguas del GTFS-RT.

Sirve para cargar un histórico guardado en disco y para rellenar los huecos en los que la ingesta
estuvo parada con las capturas que hace GitHub Actions. La base admite capturas desordenadas: una
antigua solo completa el histórico, sin pisar lo que ya se sabe de después.
"""

import gzip
import json
import logging
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, cast

from src.config import DEFAULT_USER_AGENT, RAW_DATA_DIR, ZONA_HORARIA
from src.fetchers import CapturasNubeFetcher, FetcherError
from src.pipeline.tiempo_real import procesar_tiempo_real
from src.processors.gtfs_static import GtfsStaticLoader
from src.storage import Almacenamiento

logger = logging.getLogger(__name__)

#: `YYYY-MM-DD/HH-MM-SS.json`, en UTC: el formato de `save_snapshot`, comprimido o no.
PATRON_CAPTURA = re.compile(r"(\d{4}-\d{2}-\d{2})/(\d{2}-\d{2}-\d{2})\.json(?:\.gz)?$")
PATRON_FECHA = re.compile(r"(\d{4})-?(\d{2})-?(\d{2})")

#: Las circulaciones solo se cargan con una semana de antelación: antes de eso no hay qué rellenar.
DIAS_RECUPERABLES = 7


@dataclass(frozen=True, order=True)
class Captura:
    """Copia del feed GTFS-RT en disco."""

    instante: datetime
    ruta: Path


def instante_captura(ruta: str) -> datetime | None:
    """Instante (UTC) que indica la ruta de una captura, o `None` si no es una captura."""
    if not (match := PATRON_CAPTURA.search(ruta)):
        return None
    return datetime.strptime(" ".join(match.groups()), "%Y-%m-%d %H-%M-%S").replace(tzinfo=UTC)


def buscar_capturas(directorios: Iterable[Path], desde: date | None = None) -> list[Captura]:
    """Capturas que hay en unos directorios, de la más antigua a la más reciente.

    Args:
        directorios: Directorios donde buscar, también en sus subdirectorios.
        desde: Primer día (UTC) que interesa; por defecto, todos.
    """
    capturas = [
        Captura(instante, ruta)
        for directorio in directorios
        for ruta in directorio.rglob("*.json*")
        if (instante := instante_captura(ruta.as_posix()))
        and (desde is None or instante.date() >= desde)
    ]
    return sorted(capturas)


def leer_captura(contenido: bytes) -> dict[str, Any]:
    """Interpreta el JSON de una captura, comprimido con gzip o no.

    Raises:
        ValueError: Si el contenido no es un feed en JSON.
    """
    if contenido.startswith(b"\x1f\x8b"):
        contenido = gzip.decompress(contenido)
    datos = json.loads(contenido)
    if not isinstance(datos, dict):
        raise ValueError("La captura no contiene un feed GTFS-RT")
    return cast(dict[str, Any], datos)


def importar_capturas(capturas: Sequence[Captura], storage: Almacenamiento) -> int:
    """Aplica unas capturas en orden cronológico. Las ilegibles se saltan con un aviso.

    Args:
        capturas: Capturas a importar.
        storage: Almacenamiento donde se escriben los retrasos.

    Returns:
        Número de capturas aplicadas.
    """
    aplicadas = 0
    for captura in sorted(capturas):
        try:
            datos = leer_captura(captura.ruta.read_bytes())
        except (OSError, ValueError) as error:
            logger.warning("Captura ilegible %s: %s", captura.ruta, error)
            continue
        procesar_tiempo_real(datos, captura.instante, storage, guardar_snapshot=False)
        aplicadas += 1
    calcular_dias((captura.instante for captura in capturas), storage)
    return aplicadas


def calcular_dias(instantes: Iterable[datetime], storage: Almacenamiento) -> None:
    """Recalcula el retraso en cada parada de los días a los que afectan unas capturas.

    Args:
        instantes: Instantes de las capturas aplicadas.
        storage: Almacenamiento donde se escribe.
    """
    dias = {instante.astimezone(ZONA_HORARIA).date() for instante in instantes}
    # De madrugada siguen circulando trenes del día anterior.
    for dia in sorted(dias | {dia - timedelta(days=1) for dia in dias}):
        storage.calcular_retrasos(dia)


def elegir_gtfs(zips: Iterable[Path], dia: date) -> Path:
    """GTFS vigente un día: el último publicado hasta entonces o, si no hay, el más antiguo.

    Args:
        zips: Archivos con la fecha de descarga en el nombre (`google_transit_20260217_….zip`).
        dia: Día de servicio.

    Raises:
        ValueError: Si no hay archivos o alguno no lleva la fecha en el nombre.
    """
    fechados: list[tuple[date, Path]] = []
    for ruta in zips:
        if not (match := PATRON_FECHA.search(ruta.name)):
            raise ValueError(f"El nombre del GTFS no lleva fecha: {ruta.name}")
        fechados.append((date.fromisoformat("-".join(match.groups())), ruta))
    if not fechados:
        raise ValueError("No hay ningún GTFS")

    fechados.sort()
    vigentes = [ruta for fecha, ruta in fechados if fecha <= dia]
    return vigentes[-1] if vigentes else fechados[0][1]


def cargar_programacion(
    capturas: Sequence[Captura], zips: Sequence[Path], storage: Almacenamiento
) -> int:
    """Carga los viajes de los días que cubren unas capturas, cada uno con su GTFS.

    Args:
        capturas: Capturas que se van a importar.
        zips: GTFS disponibles, con la fecha de descarga en el nombre.
        storage: Almacenamiento donde se escribe.

    Returns:
        Número de circulaciones cargadas.
    """
    dias_por_gtfs: dict[Path, list[date]] = {}
    for dia in sorted({c.instante.astimezone(ZONA_HORARIA).date() for c in capturas}):
        dias_por_gtfs.setdefault(elegir_gtfs(zips, dia), []).append(dia)

    total = 0
    for ruta, dias in dias_por_gtfs.items():
        loader = GtfsStaticLoader(ruta)
        storage.upsert_rutas(loader.cargar_rutas())
        storage.upsert_paradas(loader.cargar_paradas())
        viajes = [v for v in loader.cargar_viajes(dias[0], dias[-1]) if v.fecha in dias]
        total += storage.cargar_circulaciones(viajes)
        logger.info("%s: %d días, %d circulaciones", ruta.name, len(dias), len(viajes))
    return total


async def recuperar_huecos(
    repo: str, storage: Almacenamiento, ahora: datetime, *, base_path: Path | None = None
) -> int:
    """Aplica las capturas de la nube de los últimos días que aún no se habían aplicado.

    Args:
        repo: Repositorio de GitHub con la rama de capturas, `propietario/nombre`.
        storage: Almacenamiento donde se escriben los retrasos.
        ahora: Instante actual, con zona horaria.
        base_path: Directorio base donde se guardan las ya aplicadas. Por defecto, `RAW_DATA_DIR`.

    Returns:
        Número de capturas aplicadas.

    Raises:
        FetcherError: Si no se puede consultar el repositorio.
    """
    destino = (base_path or RAW_DATA_DIR) / "nube"
    limite = ahora - timedelta(days=DIAS_RECUPERABLES)
    aplicadas: list[datetime] = []
    async with CapturasNubeFetcher(DEFAULT_USER_AGENT, repo) as fetcher:
        try:
            arbol = (await fetcher.fetch()).data
        except FetcherError as error:
            if error.status_code != 404:
                raise
            logger.info("El repositorio %s aún no tiene capturas", repo)
            return 0
        rutas = [str(archivo["path"]) for archivo in arbol.get("tree", [])]
        pendientes = sorted(
            (instante, ruta)
            for ruta in rutas
            if (instante := instante_captura(ruta))
            and instante >= limite
            and not (destino / ruta).exists()
        )
        try:
            for instante, ruta in pendientes:
                contenido = await fetcher.descargar(ruta)
                try:
                    datos = leer_captura(contenido)
                except ValueError as error:
                    logger.warning("Captura ilegible %s: %s", ruta, error)
                else:
                    procesar_tiempo_real(datos, instante, storage, guardar_snapshot=False)
                    aplicadas.append(instante)
                # Se guarda después de aplicarla: si algo falla, se reintenta la próxima vez.
                (destino / ruta).parent.mkdir(parents=True, exist_ok=True)
                (destino / ruta).write_bytes(contenido)
        finally:
            # También si falla a medias: las ya aplicadas no se vuelven a tratar.
            calcular_dias(aplicadas, storage)

    logger.info("Capturas recuperadas de la nube: %d", len(aplicadas))
    return len(aplicadas)
