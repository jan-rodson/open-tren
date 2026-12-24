"""Proceso de fondo de la ingesta: lanza cada captura cuando le toca.

- Programación de los trenes (GTFS): cada día a las 03:20, hora de Madrid.
- Retrasos: cada minuto. La copia del feed en disco, cada 15.
- Posiciones: cada 30 segundos.
- Avisos: cada hora.
- Retraso en cada parada, para el mapa y las búsquedas: cada 5 minutos.
- Huecos: cada hora aplica las capturas que GitHub haya hecho mientras la ingesta estaba parada, si
  se indica el repositorio en `CAPTURAS_REPO`.

Todo se lanza también al arrancar, salvo con `EJECUTAR_AL_ARRANCAR=false`. Las tareas van de una en
una. Un fallo se registra y no detiene el resto: la tarea se repite cuando le vuelve a tocar.

Uso::

    DATABASE_URL=postgresql://... python -m src.pipeline.scheduler
"""

import logging
import os
import signal
import sys
import time as reloj
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from types import FrameType

import httpx

from src.config import ZONA_HORARIA
from src.pipeline.capturas import (
    capturar_avisos,
    capturar_gtfs,
    capturar_posiciones,
    capturar_retrasos,
)
from src.pipeline.recuperacion import calcular_dias, recuperar_huecos
from src.storage.almacen import Almacen

logger = logging.getLogger(__name__)

HORA_GTFS = time(3, 20)
#: El feed solo informa de la próxima parada de cada tren: con menos se saltaría algunas (ADR-012).
CADA_RETRASOS = timedelta(minutes=1)
CADA_COPIA = timedelta(minutes=15)
CADA_POSICIONES = timedelta(seconds=30)
CADA_AVISOS = timedelta(hours=1)
CADA_CALCULO = timedelta(minutes=5)
CADA_RECUPERACION = timedelta(hours=1)

#: A partir de un instante, cuándo vuelve a tocar una tarea.
Turno = Callable[[datetime], datetime]


@dataclass
class Tarea:
    """Captura que se repite."""

    nombre: str
    funcion: Callable[[], object]
    turno: Turno
    proxima: datetime


def cada(intervalo: timedelta) -> Turno:
    """Turno que se repite pasado un intervalo."""
    return lambda ahora: ahora + intervalo


def a_diario(hora: time) -> Turno:
    """Turno que se repite todos los días a la misma hora de Madrid."""

    def siguiente(ahora: datetime) -> datetime:
        local = ahora.astimezone(ZONA_HORARIA)
        turno = datetime.combine(local, hora, tzinfo=ZONA_HORARIA)
        return turno if turno > local else turno + timedelta(days=1)

    return siguiente


def crear_tareas(
    almacen: Almacen,
    ahora: datetime,
    *,
    al_arrancar: bool = True,
    capturas_repo: str = "",
    ping_url: str = "",
) -> list[Tarea]:
    """Crea las tareas de la ingesta.

    Args:
        almacen: Base donde se escribe.
        ahora: Instante de arranque, con zona horaria.
        al_arrancar: Si la primera vez tocan ya, en lugar de cuando pase su intervalo.
        capturas_repo: Repositorio de GitHub con las capturas de respaldo; vacío para no usarlas.
        ping_url: Dirección a la que se llama tras cada captura de retrasos; vacía para no avisar.
    """
    ultima_copia: datetime | None = None

    def retrasos() -> None:
        nonlocal ultima_copia
        instante = datetime.now(UTC)
        toca_copia = ultima_copia is None or instante - ultima_copia >= CADA_COPIA
        capturar_retrasos(almacen, guardar_copia=toca_copia)
        if toca_copia:
            ultima_copia = instante
        if ping_url:
            avisar_en_marcha(ping_url)

    tareas: list[tuple[str, Callable[[], object], Turno]] = [
        # La primera: sobre una base vacía, las demás no tendrían trenes que actualizar.
        ("gtfs", lambda: capturar_gtfs(almacen), a_diario(HORA_GTFS)),
        ("retrasos", retrasos, cada(CADA_RETRASOS)),
        ("posiciones", lambda: capturar_posiciones(almacen), cada(CADA_POSICIONES)),
        ("avisos", capturar_avisos, cada(CADA_AVISOS)),
        ("calculo", lambda: calcular_dias([datetime.now(UTC)], almacen), cada(CADA_CALCULO)),
    ]
    if capturas_repo:
        tareas.append(
            (
                "huecos",
                lambda: recuperar_huecos(capturas_repo, almacen, datetime.now(UTC)),
                cada(CADA_RECUPERACION),
            )
        )
    return [
        Tarea(nombre, funcion, turno, ahora if al_arrancar else turno(ahora))
        for nombre, funcion, turno in tareas
    ]


def avisar_en_marcha(url: str) -> None:
    """Dice al servicio de vigilancia que la ingesta funciona; si deja de hacerlo, este avisa.

    Un fallo al avisar solo se registra: no puede parar una captura que ha ido bien.
    """
    try:
        httpx.get(url, timeout=10).raise_for_status()
    except httpx.HTTPError as error:
        # El mensaje del error llevaría la dirección, que funciona como una contraseña.
        logger.warning("No se pudo avisar a PING_INGESTA_URL: %s", type(error).__name__)


def ejecutar_siguiente(tareas: Sequence[Tarea]) -> None:
    """Espera a la próxima tarea y la ejecuta. A igual hora, manda el orden de la lista."""
    tarea = min(tareas, key=lambda t: t.proxima)
    inicio = datetime.now(UTC)
    if tarea.proxima > inicio:
        reloj.sleep((tarea.proxima - inicio).total_seconds())
        inicio = datetime.now(UTC)
    try:
        tarea.funcion()
    except Exception:
        logger.exception("La tarea '%s' ha fallado", tarea.nombre)
    fin = datetime.now(UTC)
    logger.info("Tarea '%s': %.1f s", tarea.nombre, (fin - inicio).total_seconds())
    tarea.proxima = tarea.turno(fin)


def _parar(_senal: int, _marco: FrameType | None) -> None:
    """Termina el proceso en cuanto se le pide."""
    sys.exit()


def main() -> None:
    """Punto de entrada del contenedor `ingest`."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    # httpx apunta cada dirección a la que llama, y la de PING_INGESTA_URL es secreta.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # El primer proceso de un contenedor ignora la orden de parar si no se dice qué hacer con ella.
    signal.signal(signal.SIGTERM, _parar)

    tareas = crear_tareas(
        Almacen(os.environ["DATABASE_URL"]),
        datetime.now(UTC),
        al_arrancar=os.environ.get("EJECUTAR_AL_ARRANCAR") != "false",
        capturas_repo=os.environ.get("CAPTURAS_REPO", ""),
        ping_url=os.environ.get("PING_INGESTA_URL", ""),
    )
    logger.info("Ingesta en marcha: %s", ", ".join(tarea.nombre for tarea in tareas))
    while True:
        ejecutar_siguiente(tareas)


if __name__ == "__main__":
    main()
