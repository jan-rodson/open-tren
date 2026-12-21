"""Tests del filtro de servicios finalizados del feed GTFS-RT."""

from datetime import UTC, datetime

from src.models import Actualizacion
from src.processors.gtfs_rt import GtfsRtLoader, es_vigente, filtrar_vigentes

FEED = {
    "header": {"gtfsRealtimeVersion": "2.0", "timestamp": "0"},
    "entity": [
        {
            "id": "1",
            "tripUpdate": {
                "trip": {"tripId": "0019012026-02-20", "scheduleRelationship": "SCHEDULED"},
                "delay": 300,
            },
        },
        {
            "id": "2",
            "tripUpdate": {"trip": {"tripId": "0019012026-02-19"}, "delay": 60},
        },
        {
            "id": "3",
            "tripUpdate": {"trip": {"tripId": "0019012026-02-18"}, "delay": 0},
        },
        {"id": "4", "alert": {"headerText": "sin tripUpdate"}},
        {"id": "5", "tripUpdate": {"trip": {}, "delay": 10}},
    ],
}


def _actualizacion(trip_id: str, delay: int = 0) -> Actualizacion:
    return Actualizacion(trip_id=trip_id, delay_segundos=delay, schedule_relationship="SCHEDULED")


def test_parsear_feed_descarta_entidades_sin_viaje():
    """Given: un feed con entidades inválidas. When: se parsea. Then: solo los viajes válidos."""
    actualizaciones = GtfsRtLoader.parsear_feed(FEED)

    assert [a.trip_id for a in actualizaciones] == [
        "0019012026-02-20",
        "0019012026-02-19",
        "0019012026-02-18",
    ]
    assert actualizaciones[0].delay_segundos == 300


def test_parsear_feed_vacio():
    """Given: un feed sin entidades. When: se parsea. Then: lista vacía."""
    assert GtfsRtLoader.parsear_feed({"entity": []}) == []
    assert GtfsRtLoader.parsear_feed({}) == []


def test_es_vigente_viaje_de_hoy():
    """Given: un viaje de hoy. When: son las 23:00. Then: es vigente."""
    ahora = datetime(2026, 2, 20, 22, 0, tzinfo=UTC)  # 23:00 en Madrid

    assert es_vigente(_actualizacion("0019012026-02-20"), ahora) is True


def test_es_vigente_viaje_de_ayer_de_madrugada():
    """Given: un viaje de ayer. When: son las 04:00 de hoy. Then: sigue vigente."""
    ahora = datetime(2026, 2, 20, 3, 0, tzinfo=UTC)  # 04:00 en Madrid

    assert es_vigente(_actualizacion("0019012026-02-19"), ahora) is True


def test_es_vigente_viaje_de_ayer_pasadas_las_seis():
    """Given: un viaje de ayer. When: son las 07:00 de hoy. Then: está obsoleto."""
    ahora = datetime(2026, 2, 20, 6, 0, tzinfo=UTC)  # 07:00 en Madrid

    assert es_vigente(_actualizacion("0019012026-02-19"), ahora) is False


def test_es_vigente_viaje_de_hace_dos_dias():
    """Given: un viaje de hace dos días. When: es de madrugada. Then: está obsoleto."""
    ahora = datetime(2026, 2, 20, 3, 0, tzinfo=UTC)

    assert es_vigente(_actualizacion("0019012026-02-18"), ahora) is False


def test_es_vigente_trip_id_sin_fecha():
    """Given: un trip_id sin fecha interpretable. When: se comprueba. Then: se conserva."""
    assert es_vigente(_actualizacion("sin-fecha"), datetime(2026, 2, 20, tzinfo=UTC)) is True


def test_filtrar_vigentes_separa_por_fecha():
    """Given: viajes de hoy y de días anteriores. When: se filtran. Then: solo los de hoy."""
    actualizaciones = [
        _actualizacion("0019012026-02-20"),
        _actualizacion("0019012026-02-19"),
        _actualizacion("0019012026-02-18"),
    ]
    ahora = datetime(2026, 2, 20, 12, 0, tzinfo=UTC)

    vigentes, obsoletas = filtrar_vigentes(actualizaciones, ahora)

    assert [a.trip_id for a in vigentes] == ["0019012026-02-20"]
    assert [a.trip_id for a in obsoletas] == ["0019012026-02-19", "0019012026-02-18"]


def test_filtrar_vigentes_sin_obsoletas():
    """Given: solo viajes de hoy. When: se filtran. Then: nada queda obsoleto."""
    actualizaciones = [_actualizacion("0019012026-02-20")]

    vigentes, obsoletas = filtrar_vigentes(actualizaciones, datetime(2026, 2, 20, 12, tzinfo=UTC))

    assert len(vigentes) == 1
    assert obsoletas == []
