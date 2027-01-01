"""Lectura de los feeds GTFS-RT de Renfe: retrasos (TripUpdates) y posiciones (VehiclePositions)."""

import logging
import re
from collections.abc import Iterator
from datetime import date
from typing import Any, TypeGuard, cast

from src.models import Actualizacion, FeedPosiciones, Posicion
from src.processors.trip_id import extraer_codigo

logger = logging.getLogger(__name__)

#: Un objeto JSON del feed.
Objeto = dict[str, Any]

#: Media hora o más de adelanto es un fallo del feed, que ha llegado a dar nueve horas (ADR-026).
ADELANTO_IMPOSIBLE = -30 * 60


def _es_objeto(valor: object) -> TypeGuard[Objeto]:
    return isinstance(valor, dict)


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
            fecha = trip.get("startDate")
            if fecha is not None and (
                not isinstance(fecha, str) or not re.fullmatch(r"[0-9]{8}", fecha)
            ):
                raise ValueError("startDate debe tener el formato AAAAMMDD")
            actualizacion = Actualizacion(
                codigo_tren=extraer_codigo(str(trip.get("tripId"))),
                fecha=date.fromisoformat(fecha) if fecha is not None else None,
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


def parsear_posiciones(feed: object) -> list[Posicion]:
    """Interpreta un feed VehiclePositions.

    La cabecera del feed va una hora atrasada respecto a la hora real, así que no se usa: el
    instante de una posición es el de su captura.

    Args:
        feed: Feed ya convertido de JSON.

    Returns:
        Las posiciones válidas. El mismo vehículo sale una vez por cada variante de su viaje.

    Raises:
        ValueError: Si el feed no es una captura completa o trae entidades sin posiciones válidas.
    """
    datos = FeedPosiciones.model_validate(feed)
    posiciones: list[Posicion] = []
    for entidad in datos.entidades:
        vehiculo = entidad.get("vehicle")
        if not _es_objeto(vehiculo):
            continue
        identidad = vehiculo.get("vehicle")
        trip = vehiculo.get("trip")
        lugar = vehiculo.get("position")
        if not (_es_objeto(identidad) and _es_objeto(trip) and _es_objeto(lugar)):
            continue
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
    if datos.entidades and not posiciones:
        raise ValueError("la captura de Renfe trae entidades pero ninguna posición válida")
    return posiciones
