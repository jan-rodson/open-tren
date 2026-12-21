import logging
import re
from datetime import date, time
from pathlib import Path

import gtfs_kit as gk
from pydantic import ValidationError

from src.models.circulacion import Ruta, Viaje

logger = logging.getLogger(__name__)

PATTERN_TRIP_ID = re.compile(r"^(.+)(\d{4})-(\d{2})-(\d{2})$")
PATTERN_HORA = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})$")


class GtfsStaticLoader:
    """Carga datos del GTFS estático usando gtfs-kit."""

    def __init__(self, gtfs_path: Path):
        """Carga feed GTFS desde archivo ZIP.

        Args:
            gtfs_path: Ruta al archivo ZIP del GTFS.
        """
        self.feed = gk.read_feed(str(gtfs_path), dist_units="km")
        logger.info(
            "GTFS cargado: %d trips, %d routes", len(self.feed.trips), len(self.feed.routes)
        )

    def cargar_todos_los_viajes(self) -> list[Viaje]:
        """Carga TODOS los viajes del GTFS.

        Returns:
            Lista de Viaje con todos los viajes del feed.
        """
        resultados: list[Viaje] = []

        for idx, row in self.feed.trips.iterrows():
            trip_id = row["trip_id"]

            try:
                codigo_tren, fecha = self._extraer_codigo_y_fecha(trip_id)
                horarios = self._get_horarios(trip_id)

                resultados.append(
                    Viaje(
                        trip_id=trip_id,
                        codigo_tren=codigo_tren,
                        fecha=fecha,
                        route_id=row["route_id"],
                        hora_salida=horarios["salida"],
                        hora_llegada=horarios["llegada"],
                        delay_segundos=0,
                    )
                )
            except ValidationError as e:
                logger.error("Fila %d: error de validación: %s", idx, e)
            except ValueError as e:
                logger.warning("Fila %d: %s", idx, e)

        logger.info("Cargados %d viajes desde GTFS", len(resultados))
        return resultados

    def cargar_rutas(self) -> list[Ruta]:
        """Carga rutas con origen y destino como texto.

        Returns:
            Lista de Ruta, una por route_id con origen y destino.
        """
        resultados: list[Ruta] = []

        # Para cada route, encontrar origen y destino
        for idx, route_row in self.feed.routes.iterrows():
            route_id = route_row["route_id"]

            # Encontrar un trip representativo de esta ruta
            trips_de_ruta = self.feed.trips[self.feed.trips["route_id"] == route_id]

            if trips_de_ruta.empty:
                logger.warning("Route %s sin trips", route_id)
                continue

            # Tomar el primer trip para determinar origen/destino
            trip_id = trips_de_ruta.iloc[0]["trip_id"]
            origen, destino = self._get_origen_destino(trip_id)

            try:
                resultados.append(
                    Ruta(
                        route_id=route_id,
                        tipo_servicio=route_row.get("route_short_name", ""),
                        origen_nombre=origen,
                        destino_nombre=destino,
                    )
                )
            except ValidationError as e:
                logger.error("Error creando ruta %s: %s", route_id, e)

        logger.info("Cargadas %d rutas", len(resultados))
        return resultados

    def _extraer_codigo_y_fecha(self, trip_id: str) -> tuple[str, date]:
        """Extrae código del tren y fecha del trip_id.

        Formato esperado: [codigo]YYYY-MM-DD
        Ejemplos:
            - 0019012026-02-19 -> codigo="00190", fecha=2026-02-19
            - 56012026-02-19 -> codigo="560", fecha=2026-02-19

        Raises:
            ValueError: Si el trip_id no tiene el formato esperado.
        """
        match = PATTERN_TRIP_ID.match(trip_id)
        if not match:
            raise ValueError(f"trip_id '{trip_id}' no tiene formato esperado [codigo]YYYY-MM-DD")

        codigo = match.group(1)
        anio = int(match.group(2))
        mes = int(match.group(3))
        dia = int(match.group(4))

        try:
            fecha = date(anio, mes, dia)
        except ValueError:
            raise ValueError(
                f"trip_id '{trip_id}' con fecha inválida: {anio}-{mes:02d}-{dia:02d}"
            ) from None

        return codigo, fecha

    def _get_horarios(self, trip_id: str) -> dict[str, time]:
        """Obtiene hora de salida y llegada de un trip.

        Args:
            trip_id: ID del trip.

        Returns:
            Dict con 'salida' y 'llegada' como objetos time.
        """
        trip_stops = self.feed.stop_times[self.feed.stop_times["trip_id"] == trip_id].sort_values(
            "stop_sequence"
        )

        if trip_stops.empty:
            logger.warning("Trip %s sin stop_times", trip_id)
            return {"salida": time(0, 0), "llegada": time(0, 0)}

        primera = trip_stops.iloc[0]
        ultima = trip_stops.iloc[-1]

        return {
            "salida": self._parsear_hora(primera["departure_time"]),
            "llegada": self._parsear_hora(ultima["arrival_time"]),
        }

    def _get_origen_destino(self, trip_id: str) -> tuple[str, str]:
        """Obtiene nombres de origen y destino de un trip.

        Args:
            trip_id: ID del trip.

        Returns:
            Tupla (origen, destino).
        """
        trip_stops = self.feed.stop_times[self.feed.stop_times["trip_id"] == trip_id].sort_values(
            "stop_sequence"
        )

        if trip_stops.empty:
            return ("", "")

        primera_stop_id = trip_stops.iloc[0]["stop_id"]
        ultima_stop_id = trip_stops.iloc[-1]["stop_id"]

        # Buscar nombres de paradas
        origen = ""
        destino = ""

        origen_row = self.feed.stops[self.feed.stops["stop_id"] == primera_stop_id]
        if not origen_row.empty:
            origen = origen_row.iloc[0].get("stop_name", "")

        destino_row = self.feed.stops[self.feed.stops["stop_id"] == ultima_stop_id]
        if not destino_row.empty:
            destino = destino_row.iloc[0].get("stop_name", "")

        return (origen, destino)

    def _parsear_hora(self, hora: str) -> time:
        """Parsea hora GTFS formato H:MM:SS o HH:MM:SS.

        El GTFS puede usar horas > 24 para indicar llegada al día siguiente.
        En ese caso, convertimos a una hora válida (sin día).

        Formatos aceptados:
            - "8:30:00" -> 08:30:00
            - "13:26:00" -> 13:26:00
            - "25:30:00" -> 01:30:00 (día siguiente)

        Raises:
            ValueError: Si el formato es inválido.
        """
        match = PATTERN_HORA.match(hora)
        if not match:
            raise ValueError(f"Formato de hora inválido: '{hora}' (esperado H:MM:SS // HH:MM:SS)")

        h = int(match.group(1))
        m = int(match.group(2))
        s = int(match.group(3))

        h = h % 24

        return time(h, m, s)
