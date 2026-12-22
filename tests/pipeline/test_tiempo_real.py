"""Tests de la captura de tiempo real (pipeline)."""

from collections.abc import Collection
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from src.config import GTFS_RT_URL
from src.pipeline import tiempo_real as modulo
from src.storage import DryRunStorage

FEED: dict[str, Any] = {
    "header": {"gtfsRealtimeVersion": "2.0", "timestamp": "0"},
    "entity": [
        {"id": "1", "tripUpdate": {"trip": {"tripId": "0019012026-02-20"}, "delay": 300}},
        {"id": "2", "tripUpdate": {"trip": {"tripId": "0019012026-02-18"}, "delay": 60}},
    ],
}
AHORA = datetime(2026, 2, 20, 12, 0, tzinfo=UTC)


def test_procesar_tiempo_real_guarda_snapshot_y_actualiza(tmp_path: Path):
    """Given: dos viajes con distinta fecha en el trip_id. When: se procesa. Then: van los dos.

    La fecha del `trip_id` no es la de servicio: quien decide a qué día pertenecen es la base.
    """
    storage = DryRunStorage()

    resultado = modulo.procesar_tiempo_real(FEED, AHORA, storage, base_path=tmp_path)

    assert resultado.total == 2
    assert resultado.actualizados == 2
    assert resultado.snapshot == tmp_path / "tiempo_real" / "2026-02-20" / "12-00-00.json"
    assert resultado.snapshot is not None
    assert resultado.snapshot.exists()
    assert [op["operation"] for op in storage.operaciones] == [
        "update_delays",
        "reiniciar_ausentes",
    ]


class _StorageEspia(DryRunStorage):
    """Guarda los viajes presentes que recibe `reiniciar_ausentes`."""

    def __init__(self) -> None:
        super().__init__()
        self.reinicios: list[tuple[set[str], datetime]] = []

    def reiniciar_ausentes(self, presentes: Collection[str], ahora: datetime) -> int:
        self.reinicios.append((set(presentes), ahora))
        return 3


def test_procesar_tiempo_real_reinicia_con_todos_los_presentes(tmp_path: Path):
    """Given: un viaje con delay nulo. When: se procesa. Then: también cuenta como presente."""
    storage = _StorageEspia()
    sin_retraso = {"tripUpdate": {"trip": {"tripId": "0020012026-02-20"}, "delay": None}}
    feed = {"entity": [*FEED["entity"], sin_retraso]}

    resultado = modulo.procesar_tiempo_real(feed, AHORA, storage, base_path=tmp_path)

    assert resultado.reiniciados == 3
    assert storage.reinicios == [
        ({"0019012026-02-20", "0019012026-02-18", "0020012026-02-20"}, AHORA)
    ]


@pytest.mark.parametrize("feed", [{}, {"entity": []}, {"entity": [{"id": "1"}]}])
def test_procesar_tiempo_real_feed_vacio_no_reinicia(feed: dict[str, Any], tmp_path: Path):
    """Given: un feed sin viajes (fallo de Renfe). When: se procesa. Then: no se reinicia nada."""
    storage = _StorageEspia()

    modulo.procesar_tiempo_real(feed, AHORA, storage, base_path=tmp_path)

    assert storage.reinicios == []


def test_procesar_tiempo_real_snapshot_antiguo_no_reinicia(tmp_path: Path):
    """Given: reiniciar_ausentes False. When: se reprocesa un snapshot. Then: no se reinicia."""
    storage = _StorageEspia()

    modulo.procesar_tiempo_real(FEED, AHORA, storage, reiniciar_ausentes=False, base_path=tmp_path)

    assert storage.reinicios == []


def test_procesar_tiempo_real_sin_storage_no_escribe(tmp_path: Path):
    """Given: storage None. When: se procesa. Then: cuenta pero no escribe."""
    resultado = modulo.procesar_tiempo_real(FEED, AHORA, None, base_path=tmp_path)

    assert resultado.actualizados == 0
    assert resultado.total == 2


def test_procesar_tiempo_real_sin_snapshot(tmp_path: Path):
    """Given: guardar_snapshot False. When: se procesa. Then: no se crea el fichero."""
    resultado = modulo.procesar_tiempo_real(
        FEED, AHORA, DryRunStorage(), guardar_snapshot=False, base_path=tmp_path
    )

    assert resultado.snapshot is None
    assert list(tmp_path.iterdir()) == []


@pytest.mark.asyncio
async def test_capturar_tiempo_real_descarga_y_procesa(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Given: la API devuelve el feed. When: se captura. Then: se guarda y se actualiza."""
    monkeypatch.setattr(modulo, "RAW_DATA_DIR", tmp_path)
    with respx.mock:
        respx.get(GTFS_RT_URL).mock(return_value=httpx.Response(200, json=FEED))
        storage = DryRunStorage()

        resultado = await modulo.capturar_tiempo_real(storage)

    assert resultado.total == 2
    assert resultado.snapshot is not None and resultado.snapshot.exists()
    assert storage.operaciones[0]["count"] == resultado.total


@pytest.mark.asyncio
async def test_descargar_tiempo_real_error_http():
    """Given: la API devuelve 500. When: se descarga. Then: FetcherError tras reintentar."""
    from src.fetchers import FetcherError

    with respx.mock:
        respx.get(GTFS_RT_URL).mock(return_value=httpx.Response(500))

        with pytest.raises(FetcherError):
            await modulo.descargar_tiempo_real()
