"""Tests de la escritura de la ingesta, contra un PostgreSQL real.

Lo que decide la base (de qué día es cada tren, qué se estima...) se prueba en
`test_esquema_sql.py`.
"""

from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import psycopg
import pytest

from src.models import Actualizacion, Posicion
from src.pipeline.capturas import aplicar_retrasos
from src.processors.gtfs_static import leer_gtfs
from src.storage.almacen import Almacen
from tests.storage.conftest import Conexion

DIA = date(2026, 2, 19)
#: Las 09:00 en Madrid: el 001901 circula y el 006011 aún no ha salido.
AHORA = datetime(2026, 2, 19, 8, 0, tzinfo=UTC)


@pytest.fixture
def base(url_base: str) -> Iterator[Conexion]:
    """Conexión que ve lo que escribe la ingesta. Al terminar el test se vacían las tablas."""
    with psycopg.connect(url_base, autocommit=True) as conn:
        yield conn
        conn.execute("truncate rutas, paradas, posiciones cascade")


@pytest.fixture
def almacen(url_base: str, base: Conexion, crear_gtfs: Callable[..., Path]) -> Almacen:
    """La base, con los dos trenes del GTFS de prueba el jueves 19 y el viernes 20."""
    almacen = Almacen(url_base)
    almacen.cargar_gtfs(leer_gtfs(crear_gtfs()))
    return almacen


def test_cargar_gtfs(almacen: Almacen, base: Conexion):
    """Given: un GTFS de dos días. When: se carga. Then: están sus trenes, rutas y horarios."""
    trenes = base.execute(
        "select codigo_tren, tipo_servicio, origen_nombre, hora_salida::text, hora_llegada::text"
        " from circulaciones join rutas using (route_id) where fecha = %s order by 1",
        (DIA,),
    ).fetchall()
    paso = base.execute(
        "select nombre, llegada, salida from horarios join paradas using (parada_id)"
        " where codigo_tren = '001901' and fecha = %s and orden = 2",
        (DIA,),
    ).fetchone()

    assert trenes == [
        ("001901", "AVE", "Madrid Chamartín", "08:00:00", "10:30:00"),
        # Llega a la 01:10 del día siguiente.
        ("006011", "ALVIA", "Barcelona Sants", "23:00:00", "01:10:00"),
    ]
    assert paso == (
        "Zaragoza, Delicias",
        datetime(2026, 2, 19, 8, 15, tzinfo=UTC),
        datetime(2026, 2, 19, 8, 17, tzinfo=UTC),
    )
    assert base.execute("select count(*) from circulaciones").fetchone() == (4,)


def test_cargar_un_gtfs_nuevo_conserva_lo_que_ya_se_sabe(
    almacen: Almacen, base: Conexion, crear_gtfs: Callable[..., Path]
):
    """Given: un tren con retraso y otro que ya no circula. When: se carga. Then: queda uno."""
    almacen.actualizar_retrasos([Actualizacion(codigo_tren="001901", delay_segundos=300)], AHORA)
    nuevo = crear_gtfs(
        trips="route_id,service_id,trip_id\nR1,1,0019012026-02-19\n",
        routes="route_id,route_short_name\nR1,AVLO\n",
    )

    almacen.cargar_gtfs(leer_gtfs(nuevo, DIA, DIA))

    trenes = base.execute(
        "select codigo_tren, delay_segundos, tipo_servicio"
        " from circulaciones join rutas using (route_id) where fecha = %s",
        (DIA,),
    ).fetchall()
    assert trenes == [("001901", 300, "AVLO")]


def test_una_captura_de_retrasos(almacen: Almacen, base: Conexion):
    """Given: un tren en marcha y otro cancelado. When: llega una captura. Then: queda guardada."""
    retraso = Actualizacion(codigo_tren="001901", delay_segundos=300, proxima_parada="04040")
    cancelacion = Actualizacion(codigo_tren="006011", cancelado=True)

    assert almacen.actualizar_retrasos([retraso, cancelacion], AHORA) == 2
    assert almacen.calcular_retrasos(DIA) == 1

    trenes = base.execute(
        "select codigo_tren, delay_segundos, cancelado from circulaciones"
        " where fecha = %s order by 1",
        (DIA,),
    ).fetchall()
    assert trenes == [("001901", 300, False), ("006011", 0, True)]
    # Se sabe que va con 5 minutos hacia Zaragoza, no con cuánto llegará al final.
    en_paradas = base.execute(
        "select parada_id, delay_segundos from horarios"
        " where codigo_tren = '001901' and fecha = %s order by orden",
        (DIA,),
    ).fetchall()
    assert en_paradas == [("17000", None), ("04040", 300), ("71801", None)]


def test_cancelaciones_con_fecha_en_el_feed(almacen: Almacen, base: Conexion):
    """Given: dos cancelaciones del mismo número. When: llegan juntas. Then: cada una en su día."""
    viajes = [
        ("001901", "20260219"),
        ("001901", "20260220"),
        ("006011", "20260221"),  # No hay servicio ese día: no debe cancelar otro.
    ]
    feed = {
        "entity": [
            {
                "tripUpdate": {
                    "trip": {
                        "tripId": f"{codigo}2026-02-19",
                        "startDate": fecha,
                        "scheduleRelationship": "CANCELED",
                    }
                },
            }
            for codigo, fecha in viajes
        ]
    }

    aplicar_retrasos(feed, AHORA, almacen)

    assert base.execute(
        "select codigo_tren, fecha from circulaciones where cancelado order by codigo_tren, fecha"
    ).fetchall() == [("001901", DIA), ("001901", date(2026, 2, 20))]


def test_actualizar_posiciones(almacen: Almacen, base: Conexion):
    """Given: un tren en el mapa. When: llega un feed vacío. Then: deja de estar."""
    tren = Posicion(vehiculo_id="00190", codigo_tren="001901", latitud=41.0, longitud=-2.0)

    assert almacen.actualizar_posiciones([tren], AHORA) == 1
    assert base.execute("select fecha, latitud from posiciones").fetchall() == [(DIA, 41.0)]
    assert almacen.actualizar_posiciones([], AHORA) == 0
    assert base.execute("select count(*) from posiciones").fetchone() == (0,)
