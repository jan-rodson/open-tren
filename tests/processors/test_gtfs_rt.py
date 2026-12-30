"""Tests de la lectura de los feeds de retrasos y de posiciones."""

from typing import Any

import pytest

from src.models import Actualizacion, Posicion
from src.processors.gtfs_rt import parsear_posiciones, parsear_retrasos


def _feed(contenido: str, *objetos: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "header": {"gtfsRealtimeVersion": "2.0"},
        "entity": [{"id": "1", contenido: objeto} for objeto in objetos],
    }


# region Retrasos


def test_parsear_retrasos():
    """Given: un tren de cada clase. When: se lee. Then: cada uno, con lo que se sabe de él."""
    feed = _feed(
        "tripUpdate",
        {
            "trip": {"tripId": "0019012026-02-19", "scheduleRelationship": "SCHEDULED"},
            "delay": -60,
            "stopTimeUpdate": [{"stopId": "17000", "arrival": {"delay": -60}}],
        },
        {"trip": {"tripId": "0020012026-02-19", "scheduleRelationship": "CANCELED"}},
        {"trip": {"tripId": "0021012026-02-19"}},
        {"trip": {"tripId": "SPECIAL_9791920261222"}, "delay": 60},
        {"trip": {}, "delay": 60},
        None,
    )

    assert parsear_retrasos(feed) == [
        Actualizacion(codigo_tren="001901", delay_segundos=-60, proxima_parada="17000"),
        Actualizacion(codigo_tren="002001", cancelado=True),
        # No saber el retraso no es ir puntual.
        Actualizacion(codigo_tren="002101", delay_segundos=None),
    ]


@pytest.mark.parametrize("fecha", ["20260230", "2026-02-19", 20260219])
def test_descarta_cancelacion_con_fecha_invalida(fecha: object):
    """Given: una fecha de servicio inválida. When: se lee. Then: no se cancela otro día."""
    viaje = {
        "trip": {
            "tripId": "0019012026-02-19",
            "scheduleRelationship": "CANCELED",
            "startDate": fecha,
        }
    }

    assert parsear_retrasos(_feed("tripUpdate", viaje)) == []


@pytest.mark.parametrize(("delay", "esperado"), [(-1740, -1740), (-1800, None), (-33720, None)])
def test_parsear_retrasos_descarta_los_adelantos_imposibles(delay: int, esperado: int | None):
    """Given: un tren muy adelantado. When: se lee. Then: desde media hora, no se sabe."""
    feed = _feed("tripUpdate", {"trip": {"tripId": "0437512026-02-18"}, "delay": delay})

    assert parsear_retrasos(feed) == [Actualizacion(codigo_tren="043751", delay_segundos=esperado)]


@pytest.mark.parametrize(
    ("paradas", "esperada"),
    [
        ([{"stopId": "1", "scheduleRelationship": "SKIPPED"}, {"stopId": "2"}], "2"),
        ([{"stopId": "1", "scheduleRelationship": "SKIPPED"}], None),
        ([{"arrival": {"delay": 60}}], None),
        (None, None),
    ],
)
def test_parsear_retrasos_proxima_parada(
    paradas: list[dict[str, Any]] | None, esperada: str | None
):
    """Given: las paradas que le quedan. When: se lee. Then: la primera en la que para."""
    viaje = {"trip": {"tripId": "0019012026-02-19"}, "delay": 60, "stopTimeUpdate": paradas}

    (actualizacion,) = parsear_retrasos(_feed("tripUpdate", viaje))

    assert actualizacion.proxima_parada == esperada


# endregion

# region Posiciones


def _vehiculo(**cambios: Any) -> dict[str, Any]:
    vehiculo = {
        "trip": {"tripId": "1806512026-12-21"},
        "position": {"latitude": 42.878433, "longitude": -2.197144},
        "currentStatus": "STOPPED_AT",
        "stopId": "11300",
        "vehicle": {"id": "18065", "label": "18065"},
    }
    return vehiculo | cambios


def test_parsear_posiciones():
    """Given: un vehículo con parada y otro sin ella. When: se leen. Then: los dos."""
    posicion = Posicion(
        vehiculo_id="18065",
        codigo_tren="180651",
        latitud=42.878433,
        longitud=-2.197144,
        estado="STOPPED_AT",
        parada_id="11300",
    )

    assert parsear_posiciones(_feed("vehicle", _vehiculo(), _vehiculo(stopId=None))) == [
        posicion,
        posicion.model_copy(update={"parada_id": None}),
    ]


@pytest.mark.parametrize(
    "cambios",
    [
        {"trip": {}},
        {"vehicle": None},
        {"position": {"latitude": 42.0}},
        {"position": {"latitude": 0, "longitude": 0}},
    ],
    ids=["sin viaje", "sin vehículo", "sin longitud", "sin GPS"],
)
def test_parsear_posiciones_descarta_las_incompletas(cambios: dict[str, Any]):
    """Given: un vehículo inválido y otro bueno. When: se leen. Then: solo el bueno."""
    assert len(parsear_posiciones(_feed("vehicle", _vehiculo(**cambios), _vehiculo()))) == 1


# endregion


@pytest.mark.parametrize("feed", [{}, {"entity": []}, {"entity": [{"id": "1", "alert": {}}]}])
def test_feed_sin_trenes(feed: dict[str, Any]):
    """Given: un feed sin trenes. When: se lee. Then: nada."""
    assert parsear_retrasos(feed) == []
