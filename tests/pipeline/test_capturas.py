"""Tests de las capturas: qué llega a la base de lo que se descarga."""

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import create_autospec

import httpx
import pytest
import respx

from src.config import AVISOS_URL, GTFS_RT_URL, GTFS_STATIC_URL, POSICIONES_URL, ZONA_HORARIA
from src.models import Actualizacion, Posicion
from src.pipeline import capturas as modulo
from src.processors.gtfs_static import Gtfs
from src.storage.almacen import Almacen

AHORA = datetime(2026, 2, 20, 12, 0, tzinfo=UTC)
FEED: dict[str, Any] = {
    "entity": [
        {"tripUpdate": {"trip": {"tripId": "0019012026-02-20"}, "delay": 300}},
        {
            "tripUpdate": {
                "trip": {"tripId": "0020012026-02-18", "scheduleRelationship": "CANCELED"}
            }
        },
        {"tripUpdate": {"trip": {"tripId": "0021012026-02-20"}}},
    ]
}


@pytest.fixture
def almacen() -> Any:
    """Base de mentira que solo admite las llamadas de la de verdad."""
    return create_autospec(Almacen, instance=True)


@pytest.fixture(autouse=True)
def datos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Carpeta donde se guardan los archivos."""
    monkeypatch.setattr(modulo, "RAW_DATA_DIR", tmp_path)
    monkeypatch.setattr(modulo, "GTFS_DIR", tmp_path / "gtfs")
    return tmp_path


def test_aplicar_retrasos(almacen: Any):
    """Given: un tren del que no se dice el retraso. When: se aplica. Then: no llega a la base."""
    modulo.aplicar_retrasos(FEED, AHORA, almacen)

    almacen.actualizar_retrasos.assert_called_once_with(
        [
            Actualizacion(codigo_tren="001901", delay_segundos=300),
            Actualizacion(codigo_tren="002001", cancelado=True),
        ],
        AHORA,
    )


@pytest.mark.parametrize("guardar_copia", [True, False])
@respx.mock
def test_capturar_retrasos(almacen: Any, datos: Path, guardar_copia: bool):
    """Given: el feed de Renfe. When: se captura. Then: se aplica y, si toca, queda en disco."""
    respx.get(GTFS_RT_URL).respond(json=FEED)

    modulo.capturar_retrasos(almacen, guardar_copia=guardar_copia)

    assert almacen.actualizar_retrasos.call_count == 1
    copias = [json.loads(ruta.read_bytes()) for ruta in datos.glob("tiempo_real/*/*.json")]
    assert copias == ([FEED] if guardar_copia else [])


CABECERA_POSICIONES = {"gtfsRealtimeVersion": "2.0"}


@pytest.mark.parametrize("entidades", [{}, {"entity": []}], ids=["omitidas", "lista-vacía"])
@respx.mock
def test_capturar_posiciones(almacen: Any, entidades: dict[str, object]):
    """Given: un tren y después ninguno. When: se captura. Then: el primero deja de estar."""
    vehiculo = {
        "trip": {"tripId": "0440512026-12-20"},
        "position": {"latitude": 43.3, "longitude": -8.4},
        "vehicle": {"id": "04405"},
    }
    respx.get(POSICIONES_URL).mock(
        side_effect=[
            httpx.Response(
                200, json={"header": CABECERA_POSICIONES, "entity": [{"vehicle": vehiculo}]}
            ),
            httpx.Response(200, json={"header": CABECERA_POSICIONES} | entidades),
        ]
    )

    modulo.capturar_posiciones(almacen)
    modulo.capturar_posiciones(almacen)

    posicion = Posicion(vehiculo_id="04405", codigo_tren="044051", latitud=43.3, longitud=-8.4)
    enviadas = [llamada.args[0] for llamada in almacen.actualizar_posiciones.call_args_list]
    assert enviadas == [[posicion], []]


@pytest.mark.parametrize(
    "feed",
    [
        {"error": "servicio no disponible"},
        {"header": CABECERA_POSICIONES, "entity": {}},
        {"header": CABECERA_POSICIONES, "entity": [{"tripUpdate": {}}]},
        {"header": CABECERA_POSICIONES, "entity": [{"vehicle": {"trip": {}}}]},
        {"header": CABECERA_POSICIONES | {"incrementality": "DIFFERENTIAL"}},
    ],
    ids=["error-json", "entidades-malformadas", "otro-feed", "sin-posiciones-válidas", "parcial"],
)
@respx.mock
def test_un_feed_de_posiciones_invalido_no_sustituye_la_captura(
    almacen: Any, feed: dict[str, object]
):
    """Given: un HTTP 200 con un feed inválido. When: se captura. Then: conserva el mapa."""
    respx.get(POSICIONES_URL).respond(json=feed)

    with pytest.raises(ValueError):
        modulo.capturar_posiciones(almacen)

    almacen.actualizar_posiciones.assert_not_called()


@respx.mock
def test_si_la_descarga_falla_no_se_borra_nada(almacen: Any):
    """Given: Renfe no responde. When: se capturan las posiciones. Then: quedan las anteriores."""
    respx.get(POSICIONES_URL).respond(500)

    with pytest.raises(httpx.HTTPStatusError):
        modulo.capturar_posiciones(almacen)

    assert almacen.method_calls == []


@respx.mock
def test_capturar_avisos(datos: Path):
    """Given: los avisos de Renfe. When: se capturan. Then: quedan en disco tal cual."""
    respx.get(AVISOS_URL).respond(content='[{"titulo": "Obras en vía"}]'.encode())

    modulo.capturar_avisos()

    (copia,) = datos.glob("avisos/*/*.json")
    assert copia.read_text() == '[{"titulo": "Obras en vía"}]'


@respx.mock
def test_capturar_gtfs(almacen: Any, datos: Path, crear_gtfs: Callable[..., Path]):
    """Given: trenes todos los días. When: se captura. Then: se cargan de hoy a dentro de 7 días."""
    calendario = (
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "1,1,1,1,1,1,1,1,20260101,20991231\n"
    )
    respx.get(GTFS_STATIC_URL).respond(content=crear_gtfs(calendar=calendario).read_bytes())
    hoy = datetime.now(ZONA_HORARIA).date()

    modulo.capturar_gtfs(almacen)

    gtfs: Gtfs = almacen.cargar_gtfs.call_args.args[0]
    assert {viaje.fecha for viaje in gtfs.viajes} == {hoy + timedelta(n) for n in range(8)}
    assert len(list(datos.glob("gtfs/google_transit_*.zip"))) == 1
