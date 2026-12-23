"""Tests de los datos de ejemplo del repo contra el esquema actual."""

from datetime import date

import pytest

from src.storage.ejemplo import cargar_ejemplo, main
from tests.storage.conftest import Conexion


def test_cargar_ejemplo_base_nueva_deja_la_ultima_semana_completa(conn: Conexion):
    """Given: una base nueva, en verano. When: se carga. Then: de lunes a domingo, a su hora."""
    # Los datos son de invierno: en verano, sumar días sin más movería los trenes una hora.
    miercoles = date(2027, 7, 7)

    assert cargar_ejemplo(conn, miercoles) == (date(2027, 6, 28), date(2027, 7, 4))

    dias = conn.execute(
        "select count(distinct fecha), count(*) filter (where con_datos) > 5000,"
        " count(*) filter (where cancelado) > 0 from circulaciones"
    ).fetchone()
    assert dias == (7, True, True)
    a_otra_hora = conn.execute(
        "select count(*) from circulaciones c join horarios h using (codigo_tren, fecha)"
        " where h.orden = 1 and h.salida <> (c.fecha + c.hora_salida) at time zone 'Europe/Madrid'"
    ).fetchone()
    assert a_otra_hora == (0,)


def test_cargar_ejemplo_con_historico_no_toca_nada(conn: Conexion):
    """Given: una base con días anteriores. When: se intenta cargar. Then: se niega."""
    conn.execute(
        "insert into circulaciones (trip_id, codigo_tren, fecha, hora_salida, hora_llegada)"
        " values ('1', '1', '2026-12-22', '10:00', '12:00')"
    )

    with pytest.raises(ValueError, match="ya tiene histórico"):
        cargar_ejemplo(conn, date(2026, 12, 23))

    assert conn.execute("select count(*) from circulaciones").fetchone() == (1,)


def test_main_sin_url_devuelve_dos(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """Given: sin DATABASE_URL. When: se ejecuta. Then: avisa y devuelve 2."""
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert main([]) == 2
    assert "DATABASE_URL" in capsys.readouterr().err
