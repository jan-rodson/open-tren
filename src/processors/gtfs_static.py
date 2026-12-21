"""Carga de datos del GTFS estático con gtfs-kit."""

import logging
import re
import zipfile
from collections.abc import Iterable
from datetime import date, time
from pathlib import Path
from typing import Any

import gtfs_kit as gk

from src.models.circulacion import Ruta, Viaje
from src.processors.trip_id import extraer_codigo_y_fecha

logger = logging.getLogger(__name__)

PATTERN_HORA = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})$")

ARCHIVOS_OBLIGATORIOS = ("trips.txt", "stop_times.txt", "routes.txt", "stops.txt")


def _archivos_del_feed(gtfs_path: Path) -> set[str]:
    """Nombres de archivo (sin directorio) que contiene el feed.

    Args:
        gtfs_path: Directorio con los `.txt` del feed o archivo ZIP del feed.

    Returns:
        Conjunto con los nombres de archivo disponibles.
    """
    if gtfs_path.is_dir():
        return {p.name for p in gtfs_path.iterdir() if p.is_file()}
    if gtfs_path.is_file() and zipfile.is_zipfile(gtfs_path):
        with zipfile.ZipFile(gtfs_path) as zip_ref:
            return {Path(nombre).name for nombre in zip_ref.namelist()}
    return set()


def _texto(valor: Any) -> str:
    """Convierte un valor de DataFrame en texto, tratando los vacíos como cadena vacía."""
    if valor is None or valor != valor:  # `valor != valor` detecta NaN
        return ""
    return str(valor)


def _columna_con_suplente(extremos: Any, principal: str, suplente: str) -> dict[str, str]:
    """Hora de cada viaje tomando `principal` y, donde falta o está vacía, `suplente`.

    En GTFS la hora de salida de la primera parada (o la de llegada de la última) puede
    venir vacía, y entonces vale la otra.

    Args:
        extremos: DataFrame indexado por `trip_id` (primera o última parada de cada viaje).
        principal: Nombre de la columna preferida.
        suplente: Nombre de la columna de reserva.

    Returns:
        Diccionario `trip_id -> hora`.
    """
    principales: dict[str, Any] = (
        extremos[principal].to_dict() if principal in extremos.columns else {}
    )
    suplentes: dict[str, Any] = extremos[suplente].to_dict() if suplente in extremos.columns else {}
    return {
        trip_id: _texto(principales.get(trip_id)) or _texto(suplentes.get(trip_id))
        for trip_id in principales.keys() | suplentes.keys()
    }


class GtfsStaticLoader:
    """Carga viajes y rutas de un feed GTFS estático (directorio o ZIP)."""

    #: gtfs-kit no publica tipos: la frontera con la librería se trata como `Any`.
    feed: Any

    def __init__(self, gtfs_path: Path) -> None:
        """Lee el feed e indexa las paradas de cada viaje.

        Args:
            gtfs_path: Directorio con los `.txt` del feed o archivo ZIP del feed.

        Raises:
            FileNotFoundError: Si faltan archivos GTFS obligatorios.
            ValueError: Si el feed no tiene horarios de paradas.
        """
        disponibles = _archivos_del_feed(gtfs_path)
        faltantes = [nombre for nombre in ARCHIVOS_OBLIGATORIOS if nombre not in disponibles]
        if faltantes:
            raise FileNotFoundError(f"Archivos GTFS faltantes: {', '.join(faltantes)}")

        self.feed = gk.read_feed(str(gtfs_path), dist_units="km")
        logger.info(
            "GTFS cargado: %d trips, %d routes", len(self.feed.trips), len(self.feed.routes)
        )

        stop_times = self.feed.stop_times
        if stop_times is None or len(stop_times) == 0:
            raise ValueError("El feed GTFS no tiene stop_times")

        # `stop_sequence` llega como texto: se ordena como número para que 10 vaya después de 2.
        ordenadas = stop_times.assign(_seq=stop_times["stop_sequence"].map(int)).sort_values(
            ["trip_id", "_seq"]
        )
        primera = ordenadas.groupby("trip_id", sort=False).first()
        ultima = ordenadas.groupby("trip_id", sort=False).last()

        self._salidas = _columna_con_suplente(primera, "departure_time", "arrival_time")
        self._llegadas = _columna_con_suplente(ultima, "arrival_time", "departure_time")
        self._origen_ids: dict[str, str] = primera["stop_id"].to_dict()
        self._destino_ids: dict[str, str] = ultima["stop_id"].to_dict()

        stops = self.feed.stops
        self._nombres_parada: dict[str, str] = (
            {} if stops is None else stops.set_index("stop_id")["stop_name"].to_dict()
        )

    def cargar_viajes(self) -> list[Viaje]:
        """Carga todos los viajes del feed.

        Returns:
            Lista de Viaje con los datos estáticos de cada viaje y retraso 0.

        Raises:
            ValueError: Si algún viaje tiene un `trip_id` u horario inválido, o no tiene paradas.
        """
        viajes: list[Viaje] = []

        for _, fila in self.feed.trips.iterrows():
            trip_id = _texto(fila["trip_id"])
            codigo_tren, fecha = extraer_codigo_y_fecha(trip_id)
            hora_salida, hora_llegada = self._get_horarios(trip_id)

            viajes.append(
                Viaje(
                    trip_id=trip_id,
                    codigo_tren=codigo_tren,
                    fecha=fecha,
                    route_id=_texto(fila["route_id"]),
                    hora_salida=hora_salida,
                    hora_llegada=hora_llegada,
                    delay_segundos=0,
                )
            )

        logger.info("Cargados %d viajes desde GTFS", len(viajes))
        return viajes

    def cargar_rutas(self) -> list[Ruta]:
        """Carga las rutas con el origen y destino de un viaje representativo.

        Returns:
            Lista de Ruta, una por route_id con viajes.
        """
        resultados: list[Ruta] = []

        representantes: dict[str, str] = (
            self.feed.trips.groupby("route_id")["trip_id"].first().to_dict()
        )

        for _, fila in self.feed.routes.iterrows():
            route_id = _texto(fila["route_id"])
            trip_id = representantes.get(route_id)
            if trip_id is None:
                logger.warning("Route %s sin trips", route_id)
                continue

            origen, destino = self._get_origen_destino(trip_id)
            resultados.append(
                Ruta(
                    route_id=route_id,
                    tipo_servicio=_texto(fila.get("route_short_name")),
                    origen_nombre=origen,
                    destino_nombre=destino,
                )
            )

        logger.info("Cargadas %d rutas", len(resultados))
        return resultados

    def _extraer_codigo_y_fecha(self, trip_id: str) -> tuple[str, date]:
        """Extrae el código del tren y la fecha de servicio del `trip_id`.

        Raises:
            ValueError: Si el `trip_id` no tiene el formato esperado.
        """
        return extraer_codigo_y_fecha(trip_id)

    def _get_horarios(self, trip_id: str) -> tuple[time, time]:
        """Hora de salida y llegada de un viaje.

        Args:
            trip_id: ID del trip.

        Returns:
            Tupla `(salida, llegada)`.

        Raises:
            ValueError: Si el viaje no tiene paradas o alguna hora tiene formato inválido.
        """
        try:
            salida = self._salidas[trip_id]
            llegada = self._llegadas[trip_id]
        except KeyError:
            raise ValueError(f"Trip {trip_id} sin stop_times") from None

        return self._parsear_hora_gtfs(salida), self._parsear_hora_gtfs(llegada)

    def _get_origen_destino(self, trip_id: str) -> tuple[str, str]:
        """Nombres de las paradas de origen y destino de un viaje.

        Args:
            trip_id: ID del trip.

        Returns:
            Tupla `(origen, destino)`; vacíos si el viaje no tiene paradas.

        Raises:
            ValueError: Si el `trip_id` no es válido.
        """
        try:
            origen_id = self._origen_ids[trip_id]
            destino_id = self._destino_ids[trip_id]
        except KeyError:
            return ("", "")

        return self._nombres_parada.get(origen_id, ""), self._nombres_parada.get(destino_id, "")

    @staticmethod
    def _parsear_hora_gtfs(hora: str) -> time:
        """Parsea una hora GTFS con formato `H:MM:SS` o `HH:MM:SS`.

        El GTFS usa horas mayores de 24 para los servicios que pasan de medianoche; se
        reducen módulo 24 porque la fecha del viaje ya lleva el día de servicio.

        Raises:
            ValueError: Si el formato es inválido.
        """
        match = PATTERN_HORA.match(hora)
        if not match:
            raise ValueError(f"Formato de hora inválido: '{hora}' (esperado H:MM:SS o HH:MM:SS)")

        h = int(match.group(1)) % 24
        return time(h, int(match.group(2)), int(match.group(3)))


def viajes_en_rango(viajes: Iterable[Viaje], desde: date, hasta: date) -> list[Viaje]:
    """Viajes cuya fecha de servicio está en el intervalo `[desde, hasta]`."""
    return [v for v in viajes if desde <= v.fecha <= hasta]
