"""Tests de la interpretación del `trip_id`."""

import pytest

from src.processors.trip_id import extraer_codigo


@pytest.mark.parametrize(
    ("trip_id", "codigo"),
    [("0019012026-02-19", "001901"), ("T56012026-02-19", "T5601")],
)
def test_extraer_codigo_separa_la_fecha(trip_id: str, codigo: str):
    """Given: un trip_id válido. When: se extrae el código. Then: sin la fecha del calendario."""
    assert extraer_codigo(trip_id) == codigo


@pytest.mark.parametrize("trip_id", ["", "2026-02-19", "invalid", "SPECIAL_9791920261222"])
def test_extraer_codigo_formato_invalido(trip_id: str):
    """Given: un trip_id con otro formato. When: se extrae el código. Then: ValueError."""
    with pytest.raises(ValueError, match="no tiene formato esperado"):
        extraer_codigo(trip_id)
