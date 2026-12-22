"""Parser del feed VehiclePositions de Renfe (alta velocidad, larga y media distancia)."""

import logging
from typing import Any, cast

from pydantic import ValidationError

from src.models import Posicion

logger = logging.getLogger(__name__)


def parsear_posiciones(data: dict[str, Any]) -> list[Posicion]:
    """Convierte un feed VehiclePositions en la lista de posiciones de sus vehículos.

    El mismo vehículo aparece una vez por cada variante del viaje que hace. Las entidades sin
    viaje, vehículo o coordenadas válidas se descartan con un aviso.

    La cabecera del feed va una hora atrasada respecto a la hora real, así que no se usa: el
    instante de una posición es el de su captura.

    Args:
        data: Feed ya parseado a diccionario.

    Returns:
        Lista de posiciones, en el orden del feed.
    """
    posiciones: list[Posicion] = []
    for entidad in cast(list[dict[str, Any]], data.get("entity") or []):
        vehiculo = cast(dict[str, Any], entidad.get("vehicle") or {})
        if not vehiculo:
            continue
        posicion = cast(dict[str, Any], vehiculo.get("position") or {})
        identidad = cast(dict[str, Any], vehiculo.get("vehicle") or {})
        viaje = cast(dict[str, Any], vehiculo.get("trip") or {})
        try:
            nueva = Posicion.model_validate(
                {
                    "vehiculo_id": identidad.get("id"),
                    "trip_id": viaje.get("tripId"),
                    "latitud": posicion.get("latitude"),
                    "longitud": posicion.get("longitude"),
                    "estado": vehiculo.get("currentStatus"),
                    "parada_id": vehiculo.get("stopId"),
                }
            )
        except ValidationError as e:
            logger.warning("Posición inválida en %s: %s", entidad.get("id"), e)
            continue
        # Sin señal GPS, algunos sistemas publican (0, 0).
        if nueva.latitud == 0 and nueva.longitud == 0:
            continue
        posiciones.append(nueva)
    return posiciones
