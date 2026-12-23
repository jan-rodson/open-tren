"""Tests de la lectura del GTFS estático."""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from src.models import Horario, Parada, Ruta
from src.processors.gtfs_static import leer_gtfs, segundos_gtfs

JUEVES, VIERNES, SABADO = date(2026, 2, 19), date(2026, 2, 20), date(2026, 2, 21)
CrearGtfs = Callable[..., Path]


def test_leer_gtfs(crear_gtfs: CrearGtfs):
    """Given: un GTFS como los de Renfe. When: se lee. Then: rutas, paradas y un viaje por día."""
    gtfs = leer_gtfs(crear_gtfs())

    assert gtfs.rutas == [
        Ruta(
            route_id="R1",
            tipo_servicio="AVE",
            origen_nombre="Madrid Chamartín",
            destino_nombre="Barcelona Sants",
        ),
        Ruta(
            route_id="R2",
            tipo_servicio="ALVIA",
            origen_nombre="Barcelona Sants",
            destino_nombre="Zaragoza, Delicias",
        ),
    ]
    # El cero inicial se conserva: es un identificador, no un número.
    assert gtfs.paradas[0] == Parada(
        parada_id="04040", nombre="Zaragoza, Delicias", latitud=41.658, longitud=-0.911
    )
    assert [(viaje.fecha, viaje.codigo_tren) for viaje in gtfs.viajes] == [
        (JUEVES, "001901"),
        (JUEVES, "006011"),
        (VIERNES, "001901"),
        (VIERNES, "006011"),
    ]
    assert gtfs.viajes[2].trip_id == "0019012026-02-19"
    # La parada 10 va detrás de la 2, y quedan numeradas de una en una.
    assert gtfs.viajes[0].horarios == (
        Horario(orden=1, parada_id="17000", llegada=28800, salida=28800),
        Horario(orden=2, parada_id="04040", llegada=33300, salida=33420),
        Horario(orden=3, parada_id="71801", llegada=37800, salida=37800),
    )


def test_leer_gtfs_solo_los_dias_pedidos(crear_gtfs: CrearGtfs):
    """Given: trenes del 19 y el 20. When: se pide desde el 20. Then: solo ese día."""
    gtfs = leer_gtfs(crear_gtfs(), VIERNES, SABADO)

    assert {viaje.fecha for viaje in gtfs.viajes} == {VIERNES}


@pytest.mark.parametrize(
    ("calendario", "dias"),
    [
        ({"calendar_dates": None}, {JUEVES, VIERNES}),
        ({"calendar_dates": "1,20260220,2\n1,20260221,1\n"}, {JUEVES, SABADO}),
        ({"calendar": None, "calendar_dates": "1,20260221,1\n"}, {SABADO}),
    ],
    ids=["sin excepciones", "con excepciones", "solo excepciones"],
)
def test_leer_gtfs_calendario(
    crear_gtfs: CrearGtfs, calendario: dict[str, str | None], dias: set[date]
):
    """Given: distintos calendarios. When: se lee. Then: circula los días que dicen."""
    if excepciones := calendario["calendar_dates"]:
        calendario["calendar_dates"] = "service_id,date,exception_type\n" + excepciones

    assert {viaje.fecha for viaje in leer_gtfs(crear_gtfs(**calendario)).viajes} == dias


def test_leer_gtfs_parada_sin_hora(crear_gtfs: CrearGtfs):
    """Given: paradas sin una hora o sin ninguna. When: se lee. Then: vale la otra, o se omite."""
    ruta = crear_gtfs(
        trips="route_id,service_id,trip_id\nR1,1,0019012026-02-19\n",
        stop_times=(
            "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
            "0019012026-02-19,,23:50:00,17000,1\n"
            "0019012026-02-19,,,04040,2\n"
            "0019012026-02-19,24:10:00,,71801,3\n"
        ),
    )

    assert leer_gtfs(ruta).viajes[0].horarios == (
        Horario(orden=1, parada_id="17000", llegada=85800, salida=85800),
        Horario(orden=2, parada_id="71801", llegada=87000, salida=87000),
    )


@pytest.mark.parametrize(
    ("tablas", "error"),
    [
        ({"stops": None}, KeyError),
        ({"stop_times": "trip_id,stop_id\n"}, KeyError),
        ({"trips": "route_id,service_id,trip_id\nR1,1,0099992026-02-19\n"}, KeyError),
        ({"calendar": None, "calendar_dates": None}, ValueError),
        ({"routes": "route_id,route_short_name\nR1,AVE,sobra\n"}, ValueError),
    ],
    ids=["sin una tabla", "sin horarios", "viaje sin paradas", "sin calendario", "fila rota"],
)
def test_leer_gtfs_incompleto_falla(
    crear_gtfs: CrearGtfs, tablas: dict[str, str | None], error: type[Exception]
):
    """Given: un GTFS roto. When: se lee. Then: falla, en lugar de cargarse a medias."""
    with pytest.raises(error):
        leer_gtfs(crear_gtfs(**tablas))


@pytest.mark.parametrize(
    ("hora", "segundos"), [("8:30:00", 30600), ("08:30:00", 30600), ("25:30:15", 91815)]
)
def test_segundos_gtfs(hora: str, segundos: int):
    """Given: una hora, también pasada la medianoche. When: se convierte. Then: sus segundos."""
    assert segundos_gtfs(hora) == segundos


def test_segundos_gtfs_invalida():
    """Given: un texto que no es una hora. When: se convierte. Then: ValueError."""
    with pytest.raises(ValueError):
        segundos_gtfs("mañana")
