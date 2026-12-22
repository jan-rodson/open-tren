"""Ejecuta las capturas de forma periódica.

Es el proceso de fondo del contenedor `ingest`:

- Tiempo real: cada `INTERVALO_TIEMPO_REAL_SEGUNDOS` (60 por defecto). Los retrasos se guardan
  siempre en la base; la copia en JSON del feed, cada `INTERVALO_SNAPSHOT_MINUTOS` (15).
- Posiciones: cada `INTERVALO_POSICIONES_SEGUNDOS` (30 por defecto).
- Retrasos: cada 5 minutos calcula el retraso en cada parada, para el mapa y las búsquedas.
- Avisos: cada `INTERVALO_AVISOS_MINUTOS` (60 por defecto).
- Recuperación: cada hora aplica las capturas que GitHub Actions haya hecho mientras la ingesta
  estaba parada, si se indica el repositorio en `CAPTURAS_REPO`.
- GTFS estático: una vez al día a la hora `GTFS_HORA` (03:20 por defecto, hora de Madrid).

Con `EJECUTAR_AL_ARRANCAR=true` todas las capturas se lanzan también nada más empezar.
Un fallo en una captura se registra y no detiene el resto: se reintenta en su siguiente
ejecución.
"""

import asyncio
import logging
import os
import signal
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx

from src.config import ZONA_HORARIA, load_env
from src.pipeline.avisos import capturar_avisos
from src.pipeline.gtfs_estatico import actualizar_gtfs
from src.pipeline.posiciones import capturar_posiciones
from src.pipeline.recuperacion import calcular_dias, recuperar_huecos
from src.pipeline.tiempo_real import capturar_tiempo_real
from src.storage import Almacenamiento, SupabaseStorage

logger = logging.getLogger(__name__)

VALORES_VERDADEROS = ("1", "true", "sí", "si", "yes", "on")


#: Renfe publica las posiciones cada 15 segundos: pedirlas más a menudo no aporta nada.
MINIMO_SEGUNDOS = 15

INTERVALO_RECUPERACION = timedelta(hours=1)
INTERVALO_RETRASOS = timedelta(minutes=5)


@dataclass(frozen=True)
class Configuracion:
    """Intervalos de las capturas."""

    intervalo_tiempo_real: timedelta = timedelta(seconds=60)
    intervalo_snapshot: timedelta = timedelta(minutes=15)
    intervalo_posiciones: timedelta = timedelta(seconds=30)
    intervalo_avisos: timedelta = timedelta(minutes=60)
    hora_gtfs: time = time(3, 20)
    gtfs_dias_futuros: int = 7
    ejecutar_al_arrancar: bool = False
    #: Repositorio de GitHub con la rama de capturas; vacío para no recuperar huecos.
    capturas_repo: str = ""
    #: Dirección a la que se llama tras cada captura de retrasos; vacía para no avisar.
    ping_url: str = ""

    @classmethod
    def desde_entorno(cls, entorno: Mapping[str, str] | None = None) -> "Configuracion":
        """Lee la configuración de las variables de entorno.

        Args:
            entorno: Variables a leer; por defecto, `os.environ`.

        Raises:
            ValueError: Si alguna variable tiene un formato incorrecto.
        """
        origen = os.environ if entorno is None else entorno
        return cls(
            intervalo_tiempo_real=timedelta(
                seconds=_entero(origen, "INTERVALO_TIEMPO_REAL_SEGUNDOS", 60, MINIMO_SEGUNDOS)
            ),
            intervalo_snapshot=timedelta(minutes=_entero(origen, "INTERVALO_SNAPSHOT_MINUTOS", 15)),
            intervalo_posiciones=timedelta(
                seconds=_entero(origen, "INTERVALO_POSICIONES_SEGUNDOS", 30, MINIMO_SEGUNDOS)
            ),
            intervalo_avisos=timedelta(minutes=_entero(origen, "INTERVALO_AVISOS_MINUTOS", 60)),
            hora_gtfs=_hora(origen, "GTFS_HORA", time(3, 20)),
            gtfs_dias_futuros=_entero(origen, "GTFS_DIAS_FUTUROS", 7),
            ejecutar_al_arrancar=origen.get("EJECUTAR_AL_ARRANCAR", "").strip().lower()
            in VALORES_VERDADEROS,
            capturas_repo=origen.get("CAPTURAS_REPO", "").strip(),
            ping_url=origen.get("PING_INGESTA_URL", "").strip(),
        )


def _entero(entorno: Mapping[str, str], nombre: str, por_defecto: int, minimo: int = 1) -> int:
    """Lee un entero positivo del entorno; vacío o ausente usa `por_defecto`."""
    valor = entorno.get(nombre, "").strip()
    if not valor:
        return por_defecto
    try:
        numero = int(valor)
    except ValueError:
        raise ValueError(f"{nombre} debe ser un número entero, no '{valor}'") from None
    if numero < minimo:
        raise ValueError(f"{nombre} debe ser mayor o igual que {minimo}, no {numero}")
    return numero


def _hora(entorno: Mapping[str, str], nombre: str, por_defecto: time) -> time:
    """Lee una hora `HH:MM` del entorno; vacía o ausente usa `por_defecto`."""
    valor = entorno.get(nombre, "").strip()
    if not valor:
        return por_defecto
    try:
        partes = valor.split(":")
        return time(int(partes[0]), int(partes[1]))
    except (ValueError, IndexError):
        raise ValueError(f"{nombre} debe tener formato HH:MM, no '{valor}'") from None


def proxima_hora_diaria(ahora: datetime, hora: time, zona: ZoneInfo = ZONA_HORARIA) -> datetime:
    """Siguiente instante (UTC) en que son las `hora` en `zona`, posterior a `ahora`."""
    local = ahora.astimezone(zona)
    candidato = datetime.combine(local.date(), hora, tzinfo=zona)
    if candidato <= local:
        candidato += timedelta(days=1)
    return candidato.astimezone(UTC)


class Tarea(Protocol):
    """Captura programada."""

    nombre: str
    proxima: datetime
    funcion: Callable[[], Awaitable[object]]

    def siguiente(self, ahora: datetime) -> datetime:
        """Instante de la siguiente ejecución, a partir de `ahora`."""
        ...


@dataclass
class TareaPeriodica:
    """Captura que se repite cada cierto intervalo."""

    nombre: str
    funcion: Callable[[], Awaitable[object]]
    intervalo: timedelta
    proxima: datetime

    def siguiente(self, ahora: datetime) -> datetime:
        """Instante de la siguiente ejecución: `intervalo` después de `ahora`."""
        return ahora + self.intervalo


@dataclass
class TareaDiaria:
    """Captura que se repite cada día a la misma hora local."""

    nombre: str
    funcion: Callable[[], Awaitable[object]]
    hora: time
    proxima: datetime
    zona: ZoneInfo = ZONA_HORARIA

    def siguiente(self, ahora: datetime) -> datetime:
        """Instante de la siguiente ejecución: la próxima vez que sean las `hora`."""
        return proxima_hora_diaria(ahora, self.hora, self.zona)


Dormir = Callable[[float, asyncio.Event], Awaitable[None]]


async def dormir_o_parar(segundos: float, parada: asyncio.Event) -> None:
    """Espera `segundos`, o menos si se activa `parada` antes."""
    if segundos <= 0:
        return
    try:
        await asyncio.wait_for(parada.wait(), timeout=segundos)
    except TimeoutError:
        pass


class Programador:
    """Ejecuta unas tareas cuando les toca, hasta que se pide parar."""

    def __init__(
        self,
        tareas: Sequence[Tarea],
        *,
        reloj: Callable[[], datetime] = lambda: datetime.now(UTC),
        dormir: Dormir = dormir_o_parar,
    ) -> None:
        """Inicializa el programador.

        Args:
            tareas: Tareas a ejecutar.
            reloj: Fuente de la hora actual (inyectable para tests).
            dormir: Espera hasta el siguiente instante, o hasta que se active la parada.
        """
        if not tareas:
            raise ValueError("El programador necesita al menos una tarea")
        self.tareas = list(tareas)
        self.reloj = reloj
        self.dormir = dormir

    async def ejecutar(self, parada: asyncio.Event) -> None:
        """Bucle principal. Termina cuando se activa `parada`.

        Args:
            parada: Evento que detiene el programador de forma ordenada.
        """
        logger.info(
            "Programador iniciado con %d tareas: %s",
            len(self.tareas),
            ", ".join(t.nombre for t in self.tareas),
        )
        while not parada.is_set():
            tarea = min(self.tareas, key=lambda t: t.proxima)
            await self.dormir((tarea.proxima - self.reloj()).total_seconds(), parada)
            if parada.is_set():
                break

            await self.ejecutar_tarea(tarea)
            tarea.proxima = tarea.siguiente(self.reloj())

        logger.info("Programador detenido")

    async def ejecutar_tarea(self, tarea: Tarea) -> bool:
        """Ejecuta una tarea aislando sus errores.

        Returns:
            True si la tarea terminó sin excepción.
        """
        inicio = self.reloj()
        try:
            await tarea.funcion()
        except Exception:
            logger.exception(
                "La tarea '%s' falló; se reintenta en su siguiente ejecución", tarea.nombre
            )
            return False

        logger.info(
            "Tarea '%s' terminada en %.1f s", tarea.nombre, (self.reloj() - inicio).total_seconds()
        )
        return True


async def avisar_en_marcha(url: str) -> None:
    """Dice al servicio de vigilancia que la ingesta funciona; si deja de hacerlo, este avisa.

    Un fallo al avisar solo se registra: no puede parar una captura que ha ido bien.
    """
    try:
        async with httpx.AsyncClient(timeout=10) as cliente:
            _ = (await cliente.get(url)).raise_for_status()
    except httpx.HTTPError as error:
        # El mensaje del error llevaría la dirección, que funciona como una contraseña.
        logger.warning("No se pudo avisar a PING_INGESTA_URL: %s", type(error).__name__)


def construir_tareas(
    configuracion: Configuracion, storage: Almacenamiento | None, ahora: datetime
) -> list[Tarea]:
    """Crea las capturas del programador con su primera ejecución.

    Args:
        configuracion: Intervalos y hora del GTFS.
        storage: Almacenamiento donde se escribe; `None` para no tocar la base.
        ahora: Instante de arranque, con zona horaria.
    """
    al_arrancar = configuracion.ejecutar_al_arrancar

    ultimo_snapshot: datetime | None = None

    async def tiempo_real() -> None:
        nonlocal ultimo_snapshot
        instante = datetime.now(UTC)
        guardar = (
            ultimo_snapshot is None
            or instante - ultimo_snapshot >= configuracion.intervalo_snapshot
        )
        resultado = await capturar_tiempo_real(storage, guardar_snapshot=guardar)
        if resultado.snapshot is not None:
            ultimo_snapshot = instante
        if configuracion.ping_url:
            await avisar_en_marcha(configuracion.ping_url)

    async def posiciones() -> None:
        await capturar_posiciones(storage)

    async def avisos() -> None:
        await capturar_avisos()

    async def retrasos() -> None:
        assert storage is not None
        calcular_dias([datetime.now(UTC)], storage)

    async def recuperacion() -> None:
        assert storage is not None
        await recuperar_huecos(configuracion.capturas_repo, storage, datetime.now(UTC))

    async def gtfs() -> None:
        if storage is None:
            raise RuntimeError("La carga de GTFS necesita un almacenamiento")
        rutas, viajes = await actualizar_gtfs(storage, dias_futuros=configuracion.gtfs_dias_futuros)
        logger.info("GTFS cargado: %d rutas, %d viajes", rutas, viajes)

    # El GTFS va primero: a igual hora se ejecuta en este orden, y sobre una base vacía el
    # tiempo real no tendría viajes que actualizar.
    tareas: list[Tarea] = []
    if storage is not None:
        tareas.append(
            TareaDiaria(
                nombre="gtfs",
                funcion=gtfs,
                hora=configuracion.hora_gtfs,
                proxima=ahora
                if al_arrancar
                else proxima_hora_diaria(ahora, configuracion.hora_gtfs),
            )
        )
    tareas += [
        TareaPeriodica(
            nombre="tiempo_real",
            funcion=tiempo_real,
            intervalo=configuracion.intervalo_tiempo_real,
            proxima=ahora if al_arrancar else ahora + configuracion.intervalo_tiempo_real,
        ),
        TareaPeriodica(
            nombre="posiciones",
            funcion=posiciones,
            intervalo=configuracion.intervalo_posiciones,
            proxima=ahora if al_arrancar else ahora + configuracion.intervalo_posiciones,
        ),
        TareaPeriodica(
            nombre="avisos",
            funcion=avisos,
            intervalo=configuracion.intervalo_avisos,
            proxima=ahora if al_arrancar else ahora + configuracion.intervalo_avisos,
        ),
    ]
    if storage is not None:
        tareas.append(
            TareaPeriodica(
                nombre="retrasos",
                funcion=retrasos,
                intervalo=INTERVALO_RETRASOS,
                proxima=ahora if al_arrancar else ahora + INTERVALO_RETRASOS,
            )
        )
    if storage is not None and configuracion.capturas_repo:
        tareas.append(
            TareaPeriodica(
                nombre="recuperacion",
                funcion=recuperacion,
                intervalo=INTERVALO_RECUPERACION,
                proxima=ahora if al_arrancar else ahora + INTERVALO_RECUPERACION,
            )
        )
    return tareas


async def ejecutar_programa() -> None:
    """Punto de entrada del contenedor `ingest`.

    Lee la configuración del entorno y arranca el programador hasta recibir SIGTERM o
    SIGINT.
    """
    load_env()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # httpx apunta cada dirección a la que llama, y la de PING_INGESTA_URL es secreta.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    configuracion = Configuracion.desde_entorno()
    storage: Almacenamiento | None = SupabaseStorage()
    tareas = construir_tareas(configuracion, storage, datetime.now(UTC))

    parada = asyncio.Event()
    loop = asyncio.get_running_loop()
    for senal in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(senal, parada.set)

    await Programador(tareas).ejecutar(parada)
