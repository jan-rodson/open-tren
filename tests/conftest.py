"""Fixtures que comparten varias carpetas."""

import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest
from tenacity import wait_none

from src.descargas import descargar

#: GTFS pequeño: dos trenes que circulan el jueves 19 y el viernes 20 de febrero de 2026. Como en el
#: de Renfe, la fecha del `trip_id` es el inicio del calendario y sobran espacios al final.
TABLAS_GTFS = {
    "calendar": (
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "1,1,1,1,1,1,0,0,20260219,20260222\n"
    ),
    "calendar_dates": "service_id,date,exception_type\n",
    "routes": "route_id,route_short_name\nR1,AVE   \nR2,ALVIA \n\n",
    "stops": (
        "stop_id,stop_name,stop_lat,stop_lon   \n"
        '04040,"Zaragoza, Delicias",41.658,-0.911   \n'
        "17000,Madrid Chamartín,40.472,-3.682   \n"
        "71801,Barcelona Sants,41.379,2.140   \n"
    ),
    "trips": "route_id,service_id,trip_id\nR2,1,0060112026-02-19\nR1,1,0019012026-02-19\n",
    "stop_times": (
        "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
        "0019012026-02-19,10:30:00,10:30:00,71801,10\n"
        "0019012026-02-19,8:00:00,8:00:00,17000,1\n"
        "0019012026-02-19,09:15:00,09:17:00,04040,2\n"
        "0060112026-02-19,23:00:00,23:00:00,71801,1\n"
        "0060112026-02-19,25:10:00,25:10:00,04040,2\n"
    ),
}


@pytest.fixture
def crear_gtfs(tmp_path: Path) -> Callable[..., Path]:
    """Crea un GTFS pequeño. Los argumentos sustituyen sus tablas; una tabla `None` no está."""

    def crear(nombre: str = "google_transit_20260219_010000.zip", **tablas: str | None) -> Path:
        ruta = tmp_path / nombre
        with zipfile.ZipFile(ruta, "w") as archivo:
            for tabla, contenido in (TABLAS_GTFS | tablas).items():
                if contenido is not None:
                    archivo.writestr(f"{tabla}.txt", contenido)
        return ruta

    return crear


@pytest.fixture(autouse=True)
def sin_esperas(monkeypatch: pytest.MonkeyPatch) -> None:
    """Las descargas se reintentan sin esperar."""
    monkeypatch.setattr(descargar.retry, "wait", wait_none())
