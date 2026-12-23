r"""Importación de capturas antiguas de los retrasos.

La ingesta rellena así sus huecos de los últimos días con las capturas que hace GitHub Actions. La
base admite capturas desordenadas: una antigua solo completa el histórico, sin pisar lo que ya se
sabe de después.

También es un comando, para cargar las que haya en disco::

    docker compose run --rm -v ./data:/app/data:ro,z migrate \
        python -m src.pipeline.recuperacion data/rt --gtfs data/gtfs/google_transit_2026*.zip

Las capturas se reconocen por su ruta, `YYYY-MM-DD/HH-MM-SS.json` (UTC). Con `--gtfs` se carga antes
la programación de esos días, eligiendo para cada uno el GTFS que estaba publicado entonces; sin él
se usa la que ya haya en la base.
"""

import argparse
import gzip
import json
import logging
import os
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from http import HTTPStatus
from pathlib import Path
from typing import Any, cast

import httpx

from src.config import RAW_DATA_DIR, ZONA_HORARIA
from src.descargas import descargar
from src.pipeline.capturas import aplicar_retrasos
from src.processors.gtfs_static import leer_gtfs
from src.storage.almacen import Almacen

logger = logging.getLogger(__name__)

#: `YYYY-MM-DD/HH-MM-SS.json`, en UTC, comprimido o no.
PATRON_CAPTURA = re.compile(r"(\d{4}-\d{2}-\d{2})/(\d{2}-\d{2}-\d{2})\.json(?:\.gz)?$")
PATRON_FECHA = re.compile(r"(\d{4})-?(\d{2})-?(\d{2})")

#: Rama en la que escribe `.github/workflows/captura.yml`.
RAMA = "capturas"
#: Las circulaciones solo se cargan con una semana de antelación: antes de eso no hay qué rellenar.
DIAS_RECUPERABLES = 7


@dataclass(frozen=True, order=True)
class Captura:
    """Copia del feed de retrasos en disco."""

    instante: datetime
    ruta: Path


def instante_captura(ruta: str) -> datetime | None:
    """Instante (UTC) que indica la ruta de una captura, o `None` si no es una captura."""
    if not (partes := PATRON_CAPTURA.search(ruta)):
        return None
    return datetime.strptime(" ".join(partes.groups()), "%Y-%m-%d %H-%M-%S").replace(tzinfo=UTC)


def buscar_capturas(carpetas: Iterable[Path], desde: date | None = None) -> list[Captura]:
    """Capturas que hay en unas carpetas, de la más antigua a la más reciente.

    Args:
        carpetas: Dónde buscar, también en sus subcarpetas.
        desde: Primer día (UTC) que interesa; por defecto, todos.
    """
    return sorted(
        Captura(instante, ruta)
        for carpeta in carpetas
        for ruta in carpeta.rglob("*.json*")
        if (instante := instante_captura(ruta.as_posix()))
        and (desde is None or instante.date() >= desde)
    )


def leer_captura(contenido: bytes) -> dict[str, Any]:
    """Interpreta el JSON de una captura, comprimido con gzip o no.

    Raises:
        ValueError: Si el contenido no es un feed en JSON.
    """
    if contenido.startswith(b"\x1f\x8b"):
        contenido = gzip.decompress(contenido)
    feed = json.loads(contenido)
    if not isinstance(feed, dict):
        raise ValueError("no contiene un feed GTFS-RT")
    return cast(dict[str, Any], feed)


def importar_capturas(capturas: Sequence[Captura], almacen: Almacen) -> int:
    """Aplica unas capturas, que deben ir en orden. Las ilegibles se saltan con un aviso.

    Returns:
        Número de capturas aplicadas.
    """
    aplicadas: list[datetime] = []
    for captura in capturas:
        try:
            feed = leer_captura(captura.ruta.read_bytes())
        except (OSError, ValueError) as error:
            logger.warning("Captura ilegible %s: %s", captura.ruta, error)
            continue
        aplicar_retrasos(feed, captura.instante, almacen)
        aplicadas.append(captura.instante)
    calcular_dias(aplicadas, almacen)
    return len(aplicadas)


def calcular_dias(instantes: Iterable[datetime], almacen: Almacen) -> None:
    """Recalcula el retraso en cada parada de los días a los que afectan unas capturas."""
    dias = {instante.astimezone(ZONA_HORARIA).date() for instante in instantes}
    # De madrugada siguen circulando trenes del día anterior.
    for dia in sorted(dias | {dia - timedelta(days=1) for dia in dias}):
        almacen.calcular_retrasos(dia)


def elegir_gtfs(archivos: Iterable[Path], dia: date) -> Path:
    """GTFS vigente un día: el último publicado hasta entonces o, si no hay, el más antiguo.

    Args:
        archivos: ZIP con la fecha de descarga en el nombre (`google_transit_20260217_….zip`).
        dia: Día de servicio.

    Raises:
        ValueError: Si alguno no lleva la fecha en el nombre.
    """
    fechados: list[tuple[date, Path]] = []
    for archivo in archivos:
        if not (partes := PATRON_FECHA.search(archivo.name)):
            raise ValueError(f"El nombre del GTFS no lleva fecha: {archivo.name}")
        fechados.append((date.fromisoformat("-".join(partes.groups())), archivo))
    fechados.sort()
    vigentes = [archivo for fecha, archivo in fechados if fecha <= dia]
    return vigentes[-1] if vigentes else fechados[0][1]


def cargar_programacion(
    capturas: Iterable[Captura], archivos: Sequence[Path], almacen: Almacen
) -> None:
    """Carga los viajes de los días que cubren unas capturas, cada uno con su GTFS.

    Args:
        capturas: Capturas que se van a importar.
        archivos: GTFS disponibles, con la fecha de descarga en el nombre.
        almacen: Base donde se escribe.
    """
    dias_por_gtfs: dict[Path, list[date]] = {}
    for dia in sorted({c.instante.astimezone(ZONA_HORARIA).date() for c in capturas}):
        dias_por_gtfs.setdefault(elegir_gtfs(archivos, dia), []).append(dia)

    for archivo, dias in dias_por_gtfs.items():
        gtfs = leer_gtfs(archivo, dias[0], dias[-1])
        viajes = [viaje for viaje in gtfs.viajes if viaje.fecha in dias]
        almacen.cargar_gtfs(gtfs._replace(viajes=viajes))
        logger.info("%s: %d días, %d viajes", archivo.name, len(dias), len(viajes))


def recuperar_huecos(repo: str, almacen: Almacen, ahora: datetime) -> int:
    """Aplica las capturas de la nube de los últimos días que aún no se habían aplicado.

    Args:
        repo: Repositorio de GitHub con la rama de capturas, `propietario/nombre`.
        almacen: Base donde se escribe.
        ahora: Instante actual, con zona horaria.

    Returns:
        Número de capturas aplicadas.

    Raises:
        httpx.HTTPError: Si no se puede leer el repositorio.
    """
    carpeta = RAW_DATA_DIR / "nube"
    limite = ahora - timedelta(days=DIAS_RECUPERABLES)
    try:
        url = f"https://api.github.com/repos/{repo}/git/trees/{RAMA}?recursive=1"
        arbol = cast(dict[str, Any], descargar(url).json())
    except httpx.HTTPStatusError as error:
        if error.response.status_code != HTTPStatus.NOT_FOUND:
            raise
        logger.info("El repositorio %s aún no tiene capturas", repo)
        return 0

    rutas = [str(archivo["path"]) for archivo in arbol["tree"]]
    pendientes = sorted(
        (instante, ruta)
        for ruta in rutas
        if (instante := instante_captura(ruta))
        and instante >= limite
        and not (carpeta / ruta).exists()
    )
    aplicadas: list[datetime] = []
    try:
        for instante, ruta in pendientes:
            contenido = descargar(f"https://raw.githubusercontent.com/{repo}/{RAMA}/{ruta}").content
            try:
                feed = leer_captura(contenido)
            except ValueError as error:
                logger.warning("Captura ilegible %s: %s", ruta, error)
            else:
                aplicar_retrasos(feed, instante, almacen)
                aplicadas.append(instante)
            # Se guarda después de aplicarla: si algo falla, se reintenta la próxima vez.
            (carpeta / ruta).parent.mkdir(parents=True, exist_ok=True)
            (carpeta / ruta).write_bytes(contenido)
    finally:
        # También si falla a medias: las ya aplicadas no se vuelven a tratar.
        calcular_dias(aplicadas, almacen)

    logger.info("Capturas recuperadas de la nube: %d", len(aplicadas))
    return len(aplicadas)


def main() -> None:
    """Importa en la base de `DATABASE_URL` las capturas que haya en unas carpetas."""
    parser = argparse.ArgumentParser(description="Importa capturas del feed de retrasos")
    parser.add_argument("carpetas", type=Path, nargs="+", help="Carpetas con capturas")
    parser.add_argument(
        "--gtfs", type=Path, nargs="+", help="Archivos ZIP con la fecha de descarga en el nombre"
    )
    parser.add_argument("--desde", type=date.fromisoformat, help="Primer día (YYYY-MM-DD, UTC)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    # Son miles de capturas: una línea por cada una no dice nada.
    logging.getLogger("src.pipeline.capturas").setLevel(logging.WARNING)

    capturas = buscar_capturas(args.carpetas, args.desde)
    if not capturas:
        parser.error("no hay capturas en esas carpetas")
    logger.info(
        "%d capturas, de %s a %s", len(capturas), capturas[0].instante, capturas[-1].instante
    )

    almacen = Almacen(os.environ["DATABASE_URL"])
    if args.gtfs:
        cargar_programacion(capturas, args.gtfs, almacen)
    logger.info("Capturas aplicadas: %d", importar_capturas(capturas, almacen))


if __name__ == "__main__":
    main()
