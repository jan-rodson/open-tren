"""Tests de los helpers de trip_id."""

from datetime import date

import pytest

from src.processors.trip_id import extraer_codigo_y_fecha, extraer_fecha


def test_extraer_codigo_y_fecha_codigo_cinco_digitos():
    """Given: un trip_id con código de cinco dígitos. When: se parsea. Then: código y fecha."""
    assert extraer_codigo_y_fecha("0019012026-02-19") == ("001901", date(2026, 2, 19))


def test_extraer_codigo_y_fecha_codigo_con_letras():
    """Given: un trip_id con código alfanumérico. When: se parsea. Then: código y fecha."""
    assert extraer_codigo_y_fecha("T56012026-02-19") == ("T5601", date(2026, 2, 19))


def test_extraer_codigo_y_fecha_formato_invalido():
    """Given: un trip_id sin código. When: se parsea. Then: lanza ValueError."""
    with pytest.raises(ValueError, match="no tiene formato esperado"):
        extraer_codigo_y_fecha("2026-02-19")


def test_extraer_codigo_y_fecha_fecha_invalida():
    """Given: un trip_id con 30 de febrero. When: se parsea. Then: lanza ValueError."""
    with pytest.raises(ValueError, match="fecha inválida"):
        extraer_codigo_y_fecha("0019012026-02-30")


def test_extraer_fecha_valida():
    """Given: un trip_id válido. When: se extrae la fecha. Then: devuelve la fecha."""
    assert extraer_fecha("0019012026-02-19") == date(2026, 2, 19)


@pytest.mark.parametrize("trip_id", ["", "invalid", "0019012026-13-01"])
def test_extraer_fecha_invalida_devuelve_none(trip_id: str):
    """Given: un trip_id que no se puede interpretar. When: se extrae. Then: None."""
    assert extraer_fecha(trip_id) is None
