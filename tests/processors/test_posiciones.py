"""Tests del parser de VehiclePositions."""

from typing import Any

import pytest

from src.models import Posicion
from src.processors.posiciones import parsear_posiciones


def _entidad(**cambios: Any) -> dict[str, Any]:
    vehiculo: dict[str, Any] = {
        "trip": {"tripId": "1806512026-12-21"},
        "position": {"latitude": 42.878433, "longitude": -2.197144},
        "currentStatus": "STOPPED_AT",
        "stopId": "11300",
        "vehicle": {"id": "18065", "label": "18065"},
    }
    return {"id": "VP_18065", "vehicle": vehiculo | cambios}


def test_parsear_posiciones_lee_todos_los_campos():
    """Given: una entidad completa. When: se parsea. Then: posición con parada y estado."""
    assert parsear_posiciones({"entity": [_entidad()]}) == [
        Posicion(
            vehiculo_id="18065",
            trip_id="1806512026-12-21",
            latitud=42.878433,
            longitud=-2.197144,
            estado="STOPPED_AT",
            parada_id="11300",
        )
    ]


def test_parsear_posiciones_sin_parada():
    """Given: una variante sin stopId. When: se parsea. Then: se conserva sin parada."""
    entidad = _entidad()
    del entidad["vehicle"]["stopId"]

    (posicion,) = parsear_posiciones({"entity": [entidad]})

    assert posicion.parada_id is None


@pytest.mark.parametrize(
    "cambios",
    [
        {"trip": {}},
        {"vehicle": None},
        {"position": {"latitude": 42.0}},
        {"position": {"latitude": 0, "longitude": 0}},
    ],
    ids=["sin-viaje", "sin-vehiculo", "sin-longitud", "sin-gps"],
)
def test_parsear_posiciones_descarta_las_incompletas(cambios: dict[str, Any]):
    """Given: una entidad inválida y otra buena. When: se parsean. Then: solo la buena."""
    feed = {"entity": [_entidad(**cambios), _entidad()]}

    assert len(parsear_posiciones(feed)) == 1


@pytest.mark.parametrize("feed", [{}, {"entity": []}, {"entity": [{"id": "1"}]}])
def test_parsear_posiciones_feed_vacio(feed: dict[str, Any]):
    """Given: un feed sin vehículos. When: se parsea. Then: lista vacía."""
    assert parsear_posiciones(feed) == []
