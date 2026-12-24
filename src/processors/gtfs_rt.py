"""Lectura de los feeds GTFS-RT de Renfe: retrasos (TripUpdates) y posiciones (VehiclePositions)."""

import logging
from collections.abc import Iterator
from typing import Any, cast

from src.models import Actualizacion, Posicion
from src.processors.trip_id import extraer_codigo

logger = logging.getLogger(__name__)

#: Un objeto JSON del feed.
Objeto = dict[str, Any]

#: Media hora o más de adelanto es un fallo del feed, que ha llegado a dar nueve horas (ADR-026).
ADELANTO_IMPOSIBLE = -30 * 60


def _entidades(feed: Objeto, contenido: str) -> Iterator[Objeto]:
    """Los objetos de un tipo (`tripUpdate` o `vehicle`) que trae el feed."""
    for entidad in cast(list[Objeto], feed.get("entity") or []):
        if objeto := entidad.get(contenido):
            yield objeto


def parsear_retrasos(feed: Objeto) -> list[Actualizacion]:
    """Interpreta un feed TripUpdates.

    Los trenes especiales (`SPECIAL_…`) se descartan: no están en el GTFS.

    Args:
        feed: Feed ya convertido de JSON.

    Returns:
        Lo que dice de cada tren, también de los que no trae el retraso.
    """
    actualizaciones: list[Actualizacion] = []
    for viaje in _entidades(feed, "tripUpdate"):
        trip = cast(Objeto, viaje.get("trip") or {})
        paradas = cast(list[Objeto], viaje.get("stopTimeUpdate") or [])
        siguientes = [
            p.get("stopId") for p in paradas if p.get("scheduleRelationship") != "SKIPPED"
        ]
        try:
            actualizacion = Actualizacion(
                codigo_tren=extraer_codigo(str(trip.get("tripId"))),
                delay_segundos=viaje.get("delay"),
                cancelado=trip.get("scheduleRelationship") == "CANCELED",
                proxima_parada=next(filter(None, siguientes), None),
            )
        except ValueError as error:
            logger.debug("Viaje descartado: %s", error)
            continue
        if (actualizacion.delay_segundos or 0) <= ADELANTO_IMPOSIBLE:
            actualizacion.delay_segundos = None
        actualizaciones.append(actualizacion)
    return actualizaciones


def parsear_posiciones(feed: Objeto) -> list[Posicion]:
    """Interpreta un feed VehiclePositions.

    La cabecera del feed va una hora atrasada respecto a la hora real, así que no se usa: el
    instante de una posición es el de su captura.

    Args:
        feed: Feed ya convertido de JSON.

    Returns:
        Las posiciones válidas. El mismo vehículo sale una vez por cada variante de su viaje.
    """
    posiciones: list[Posicion] = []
    for vehiculo in _entidades(feed, "vehicle"):
        identidad = cast(Objeto, vehiculo.get("vehicle") or {})
        trip = cast(Objeto, vehiculo.get("trip") or {})
        lugar = cast(Objeto, vehiculo.get("position") or {})
        try:
            posicion = Posicion.model_validate(
                {
                    "vehiculo_id": identidad.get("id"),
                    "codigo_tren": extraer_codigo(str(trip.get("tripId"))),
                    "latitud": lugar.get("latitude"),
                    "longitud": lugar.get("longitude"),
                    "estado": vehiculo.get("currentStatus"),
                    "parada_id": vehiculo.get("stopId"),
                }
            )
        except ValueError as error:
            logger.debug("Posición descartada: %s", error)
            continue
        # Sin señal GPS, algunos sistemas publican (0, 0).
        if (posicion.latitud, posicion.longitud) != (0, 0):
            posiciones.append(posicion)
    return posiciones
