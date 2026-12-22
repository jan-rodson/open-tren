"""Carga de datos del GTFS estático con gtfs-kit."""

import logging
import re
import zipfile
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import gtfs_kit as gk
import pandas as pd

from src.models import Horario, Parada, Ruta, Viaje
from src.processors.trip_id import extraer_codigo

logger = logging.getLogger(__name__)

PATTERN_HORA = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})$")

ARCHIVOS_OBLIGATORIOS = ("trips.txt", "stop_times.txt", "routes.txt", "stops.txt")
#: Sin al menos uno de los dos no se sabe qué días circula cada viaje.
ARCHIVOS_CALENDARIO = ("calendar.txt", "calendar_dates.txt")

DIAS_SEMANA = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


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
    if pd.isna(valor):  # None, NaN o pd.NA, según el tipo de la columna
        return ""
    return str(valor)


def _fecha_gtfs(valor: Any) -> date:
    """Fecha de una columna con formato `YYYYMMDD`, venga como texto o como número."""
    return datetime.strptime(_texto(valor), "%Y%m%d").date()


def segundos_gtfs(hora: str) -> int:
    """Segundos desde el inicio del día de servicio de una hora GTFS (`H:MM:SS`).

    Raises:
        ValueError: Si el formato es inválido.
    """
    match = PATTERN_HORA.match(hora)
    if not match:
        raise ValueError(f"Formato de hora inválido: '{hora}' (esperado H:MM:SS o HH:MM:SS)")
    return int(match.group(1)) * 3600 + int(match.group(2)) * 60 + int(match.group(3))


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
        if disponibles.isdisjoint(ARCHIVOS_CALENDARIO):
            faltantes.append(" o ".join(ARCHIVOS_CALENDARIO))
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
        self._paradas_por_viaje: dict[str, list[tuple[Any, ...]]] = {}
        columnas = ["trip_id", "_seq", "stop_id", "arrival_time", "departure_time"]
        for trip_id, *paso in ordenadas.reindex(columns=columnas).itertuples(index=False):
            self._paradas_por_viaje.setdefault(_texto(trip_id), []).append(tuple(paso))

        stops = self.feed.stops
        self._nombres_parada: dict[str, str] = (
            {} if stops is None else stops.set_index("stop_id")["stop_name"].to_dict()
        )

    def rango_fechas(self) -> tuple[date, date]:
        """Primer y último día en que circula algún viaje del feed.

        Raises:
            ValueError: Si ningún servicio circula ningún día.
        """
        fechas = [f for dias in self._fechas_por_servicio().values() for f in dias]
        if not fechas:
            raise ValueError("El feed GTFS no tiene ningún día de servicio")
        return min(fechas), max(fechas)

    def _fechas_por_servicio(self) -> dict[str, set[date]]:
        """Días en que circula cada `service_id`, según el calendario y sus excepciones."""
        fechas: dict[str, set[date]] = {}

        if self.feed.calendar is not None:
            for fila in self.feed.calendar.to_dict("records"):
                inicio, fin = _fecha_gtfs(fila["start_date"]), _fecha_gtfs(fila["end_date"])
                circula = [_texto(fila[dia]) == "1" for dia in DIAS_SEMANA]
                fechas[_texto(fila["service_id"])] = {
                    dia
                    for n in range((fin - inicio).days + 1)
                    if circula[(dia := inicio + timedelta(days=n)).weekday()]
                }

        if self.feed.calendar_dates is not None:
            for fila in self.feed.calendar_dates.to_dict("records"):
                dias = fechas.setdefault(_texto(fila["service_id"]), set())
                match _texto(fila["exception_type"]):
                    case "1":  # servicio añadido
                        dias.add(_fecha_gtfs(fila["date"]))
                    case "2":  # servicio suprimido
                        dias.discard(_fecha_gtfs(fila["date"]))
                    case otro:
                        logger.warning("exception_type desconocido: %s", otro)

        return fechas

    def cargar_viajes(self, desde: date | None = None, hasta: date | None = None) -> list[Viaje]:
        """Carga las circulaciones del feed: un `Viaje` por cada día en que circula cada trip.

        Args:
            desde: Primer día de servicio, incluido; por defecto, el primero del feed.
            hasta: Último día de servicio, incluido; por defecto, el último del feed.

        Returns:
            Lista de Viaje ordenada por fecha, con sus paradas y retraso 0.

        Raises:
            ValueError: Si algún viaje tiene un `trip_id` u horario inválido, o no tiene paradas.
        """
        fechas_por_servicio = self._fechas_por_servicio()
        viajes: list[Viaje] = []

        for fila in self.feed.trips.to_dict("records"):
            fechas = [
                fecha
                for fecha in fechas_por_servicio.get(_texto(fila["service_id"]), ())
                if (desde is None or fecha >= desde) and (hasta is None or fecha <= hasta)
            ]
            if not fechas:
                continue

            trip_id = _texto(fila["trip_id"])
            hora_salida, hora_llegada = self._get_horarios(trip_id)
            base = Viaje(
                trip_id=trip_id,
                codigo_tren=extraer_codigo(trip_id),
                fecha=fechas[0],
                route_id=_texto(fila["route_id"]),
                hora_salida=hora_salida,
                hora_llegada=hora_llegada,
                delay_segundos=0,
                horarios=self._get_paradas(trip_id),
            )
            viajes += [base.model_copy(update={"fecha": fecha}) for fecha in fechas]

        viajes.sort(key=lambda v: (v.fecha, v.codigo_tren))
        logger.info("Cargadas %d circulaciones desde GTFS", len(viajes))
        return viajes

    def cargar_paradas(self) -> list[Parada]:
        """Carga las estaciones del feed con sus coordenadas."""
        return [
            Parada(
                parada_id=_texto(fila["stop_id"]),
                nombre=_texto(fila["stop_name"]),
                latitud=float(fila["stop_lat"]),
                longitud=float(fila["stop_lon"]),
            )
            for fila in self.feed.stops.to_dict("records")
        ]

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

    def _get_paradas(self, trip_id: str) -> tuple[Horario, ...]:
        """Paradas de un viaje en orden, numeradas desde 1.

        Si falta la llegada o la salida de una parada, vale la otra; si faltan las dos, la parada
        no tiene hora publicada y se omite.

        Raises:
            ValueError: Si alguna hora tiene formato inválido.
        """
        horarios: list[Horario] = []
        for _seq, parada_id, llegada, salida in self._paradas_por_viaje.get(trip_id, []):
            llegada, salida = _texto(llegada) or _texto(salida), _texto(salida) or _texto(llegada)
            if not llegada:
                continue
            horarios.append(
                Horario(
                    orden=len(horarios) + 1,
                    parada_id=_texto(parada_id),
                    llegada=segundos_gtfs(llegada),
                    salida=segundos_gtfs(salida),
                )
            )
        return tuple(horarios)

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
        horas, resto = divmod(segundos_gtfs(hora), 3600)
        return time(horas % 24, resto // 60, resto % 60)
