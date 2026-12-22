"""Tests de la captura de posiciones (pipeline)."""

import httpx
import pytest
import respx

from src.config import POSICIONES_URL
from src.fetchers import FetcherError
from src.pipeline.posiciones import capturar_posiciones
from src.storage import DryRunStorage

FEED = {
    "entity": [
        {
            "vehicle": {
                "trip": {"tripId": f"04405{variante}2026-12-20"},
                "position": {"latitude": 43.3, "longitude": -8.4},
                "vehicle": {"id": "04405"},
            }
        }
        for variante in (1, 2)
    ]
}


@pytest.mark.asyncio
async def test_capturar_posiciones_envia_todas_las_variantes():
    """Given: un vehículo con dos variantes. When: se captura. Then: la base recibe las dos."""
    storage = DryRunStorage()
    with respx.mock:
        respx.get(POSICIONES_URL).mock(return_value=httpx.Response(200, json=FEED))

        await capturar_posiciones(storage)

    (operacion,) = storage.operaciones
    assert (operacion["operation"], operacion["count"]) == ("actualizar_posiciones", 2)


@pytest.mark.asyncio
async def test_capturar_posiciones_sin_storage_cuenta_vehiculos():
    """Given: storage None. When: se captura. Then: cuenta vehículos, no variantes."""
    with respx.mock:
        respx.get(POSICIONES_URL).mock(return_value=httpx.Response(200, json=FEED))

        assert await capturar_posiciones(None) == 1


@pytest.mark.asyncio
async def test_capturar_posiciones_error_http():
    """Given: la API devuelve 404. When: se captura. Then: FetcherError y no se borra nada."""
    storage = DryRunStorage()
    with respx.mock:
        respx.get(POSICIONES_URL).mock(return_value=httpx.Response(404))

        with pytest.raises(FetcherError):
            await capturar_posiciones(storage)

    assert storage.operaciones == []
