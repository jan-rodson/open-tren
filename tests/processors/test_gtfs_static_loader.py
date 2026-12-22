"""Tests para GtfsStaticLoader."""

from datetime import date, time
from pathlib import Path

import pytest

from src.models import Horario
from src.processors.gtfs_static import GtfsStaticLoader, segundos_gtfs


def _calendario(gtfs_dir: Path, *excepciones: str) -> None:
    """Escribe un servicio `1` que solo circula los días añadidos (por defecto, el 19/2)."""
    filas = excepciones or ("1,20260219,1",)
    (gtfs_dir / "calendar_dates.txt").write_text(
        "service_id,date,exception_type\n" + "\n".join(filas) + "\n"
    )


def test_validar_archivos_faltan_archivos(tmp_path: Path):
    """Test que lanza FileNotFoundError si faltan archivos GTFS."""
    gtfs_dir = tmp_path / "gtfs"
    gtfs_dir.mkdir()
    (gtfs_dir / "trips.txt").write_text("trip_id\n1\n")

    with pytest.raises(FileNotFoundError, match="Archivos GTFS faltantes"):
        GtfsStaticLoader(gtfs_dir)


def test_cargar_viajes_exitoso(gtfs_static_files: Path):
    """Test carga exitosa de viajes."""
    loader = GtfsStaticLoader(gtfs_static_files)
    viajes = loader.cargar_viajes(hasta=date(2026, 2, 19))

    assert [v.codigo_tren for v in viajes] == ["T001901", "T001902", "T5601"]
    assert viajes[0].trip_id == "T0019012026-02-19"
    assert viajes[0].codigo_tren == "T001901"
    assert viajes[0].fecha == date(2026, 2, 19)
    assert viajes[0].hora_salida == time(8, 0)
    assert viajes[0].hora_llegada == time(12, 0)
    assert viajes[0].delay_segundos == 0


def test_cargar_viajes_formato_hora_invalido(tmp_path: Path):
    """Test que lanza ValueError con formato de hora inválido."""
    gtfs_dir = tmp_path / "gtfs"
    gtfs_dir.mkdir()

    (gtfs_dir / "trips.txt").write_text("trip_id,service_id,route_id\nT120260219-2026-02-19,1,R1\n")
    (gtfs_dir / "stop_times.txt").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
        "T120260219-2026-02-19,17000,1,invalid,08:00:00\n"
    )
    (gtfs_dir / "routes.txt").write_text("route_id,route_short_name\nR1,AVE\n")
    _calendario(gtfs_dir)
    (gtfs_dir / "stops.txt").write_text("stop_id,stop_name,stop_lat,stop_lon\n17000,M,40,3\n")

    loader = GtfsStaticLoader(gtfs_dir)

    with pytest.raises(ValueError, match="Formato de hora inválido"):
        loader.cargar_viajes()


def test_cargar_viajes_codigo_vacio(tmp_path: Path):
    """Test que maneja trip_id sin código antes de la fecha."""
    gtfs_dir = tmp_path / "gtfs"
    gtfs_dir.mkdir()

    (gtfs_dir / "trips.txt").write_text("trip_id,service_id,route_id\n2026-02-19,1,R1\n")
    (gtfs_dir / "stop_times.txt").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
        "2026-02-19,MAD,1,08:00:00,08:00:00\n"
    )
    (gtfs_dir / "routes.txt").write_text("route_id,route_short_name\nR1,AVE\n")
    _calendario(gtfs_dir)
    (gtfs_dir / "stops.txt").write_text("stop_id,stop_name,stop_lat,stop_lon\nMAD,M,40,3\n")

    loader = GtfsStaticLoader(gtfs_dir)
    with pytest.raises(ValueError, match="no tiene formato esperado"):
        loader.cargar_viajes()


@pytest.mark.parametrize("sin_fecha", ["T001901", "T0019012026-02"])
def test_cargar_viajes_trip_id_sin_fecha(tmp_path: Path, sin_fecha: str):
    """Given: un trip_id sin fecha completa. When: se carga. Then: ValueError."""
    gtfs_dir = tmp_path / "gtfs"
    gtfs_dir.mkdir()

    (gtfs_dir / "trips.txt").write_text("trip_id,service_id,route_id\n" + sin_fecha + ",1,R1\n")
    (gtfs_dir / "stop_times.txt").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
        f"{sin_fecha},MAD,1,08:00:00,08:00:00\n"
    )
    (gtfs_dir / "routes.txt").write_text("route_id,route_short_name\nR1,AVE\n")
    _calendario(gtfs_dir)
    (gtfs_dir / "stops.txt").write_text("stop_id,stop_name,stop_lat,stop_lon\nMAD,M,40,3\n")

    loader = GtfsStaticLoader(gtfs_dir)
    with pytest.raises(ValueError, match="no tiene formato esperado"):
        loader.cargar_viajes()


def test_cargar_rutas_exitoso(gtfs_static_files: Path):
    """Test carga exitosa de rutas."""
    loader = GtfsStaticLoader(gtfs_static_files)
    rutas = loader.cargar_rutas()

    assert len(rutas) == 2

    ruta_r1 = next(r for r in rutas if r.route_id == "R1")
    assert ruta_r1.tipo_servicio == "AVE"
    assert ruta_r1.origen_nombre == "Madrid Atocha"
    assert ruta_r1.destino_nombre == "Zaragoza Delicias"

    ruta_r2 = next(r for r in rutas if r.route_id == "R2")
    assert ruta_r2.tipo_servicio == "AVE"
    assert ruta_r2.origen_nombre == "Madrid Atocha"
    assert ruta_r2.destino_nombre == "Barcelona Sants"


def test_cargar_rutas_route_sin_paradas(tmp_path: Path):
    """Test que maneja routes sin paradas asociadas."""
    gtfs_dir = tmp_path / "gtfs"
    gtfs_dir.mkdir()

    (gtfs_dir / "trips.txt").write_text("trip_id,service_id,route_id\nT1,1,R1\n")
    (gtfs_dir / "stop_times.txt").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time\nT1,17000,1,08:00:00\n"
    )
    (gtfs_dir / "routes.txt").write_text("route_id,route_short_name\nR1,AVE\n")
    _calendario(gtfs_dir)
    (gtfs_dir / "stops.txt").write_text("stop_id,stop_name,stop_lat,stop_lon\n17000,Madrid,40,3\n")

    loader = GtfsStaticLoader(gtfs_dir)
    rutas = loader.cargar_rutas()

    assert len(rutas) == 1
    assert rutas[0].origen_nombre == "Madrid"
    assert rutas[0].destino_nombre == "Madrid"


def test_parsear_hora_gtfs_formato_h(gtfs_static_files: Path):
    """Test parsing de hora con formato H:MM:SS."""
    loader = GtfsStaticLoader(gtfs_static_files)
    hora = loader._parsear_hora_gtfs("8:30:00")

    assert hora == time(8, 30)


def test_parsear_hora_gtfs_formato_hh(gtfs_static_files: Path):
    """Test parsing de hora con formato HH:MM:SS."""
    loader = GtfsStaticLoader(gtfs_static_files)
    hora = loader._parsear_hora_gtfs("13:26:00")

    assert hora == time(13, 26)


def test_parsear_hora_gtfs_formato_invalido(gtfs_static_files: Path):
    """Test que lanza ValueError con formato inválido."""
    loader = GtfsStaticLoader(gtfs_static_files)

    with pytest.raises(ValueError, match="Formato de hora inválido"):
        loader._parsear_hora_gtfs("invalid")


def test_validar_archivos_sin_calendario(gtfs_static_files: Path):
    """Given: un feed sin calendario. When: se lee. Then: falla, no se sabe cuándo circulan."""
    (gtfs_static_files / "calendar.txt").unlink()

    with pytest.raises(FileNotFoundError, match="calendar.txt o calendar_dates.txt"):
        GtfsStaticLoader(gtfs_static_files)


def test_cargar_viajes_uno_por_dia_de_servicio(gtfs_static_files: Path):
    """Given: un calendario de L-V del 19 al 22. When: se carga. Then: jueves 19 y viernes 20.

    El `trip_id` lleva el 19 los dos días: es el inicio del calendario, no la fecha de servicio.
    """
    viajes = GtfsStaticLoader(gtfs_static_files).cargar_viajes()

    del_tren = [v for v in viajes if v.codigo_tren == "T001901"]
    assert [v.fecha for v in del_tren] == [date(2026, 2, 19), date(2026, 2, 20)]
    assert {v.trip_id for v in del_tren} == {"T0019012026-02-19"}


def test_cargar_viajes_aplica_las_excepciones(gtfs_static_files: Path):
    """Given: el 20 suprimido y el 21 añadido. When: se carga. Then: circula el 19 y el 21."""
    _calendario(gtfs_static_files, "1,20260220,2", "1,20260221,1")
    loader = GtfsStaticLoader(gtfs_static_files)

    assert {v.fecha for v in loader.cargar_viajes()} == {date(2026, 2, 19), date(2026, 2, 21)}
    assert loader.rango_fechas() == (date(2026, 2, 19), date(2026, 2, 21))


def test_cargar_viajes_filtra_por_rango(gtfs_static_files: Path):
    """Given: viajes del 19 y el 20. When: se pide desde el 20. Then: solo los del 20."""
    viajes = GtfsStaticLoader(gtfs_static_files).cargar_viajes(desde=date(2026, 2, 20))

    assert {v.fecha for v in viajes} == {date(2026, 2, 20)}


def test_cargar_viajes_incluye_las_paradas_intermedias(gtfs_static_files: Path):
    """Given: un viaje de tres paradas. When: se carga. Then: lleva las tres en orden."""
    viaje = GtfsStaticLoader(gtfs_static_files).cargar_viajes()[0]

    assert viaje.horarios == (
        Horario(orden=1, parada_id="17000", llegada=8 * 3600, salida=8 * 3600),
        Horario(orden=2, parada_id="08001", llegada=37800, salida=38100),
        Horario(orden=3, parada_id="50012", llegada=12 * 3600, salida=12 * 3600),
    )


def test_cargar_viajes_parada_sin_una_de_las_horas(gtfs_static_files: Path):
    """Given: paradas sin llegada o sin ninguna hora. When: se carga. Then: la otra, o se omite."""
    (gtfs_static_files / "stop_times.txt").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
        "T0019012026-02-19,17000,1,,23:50:00\n"
        "T0019012026-02-19,08001,2,,\n"
        "T0019012026-02-19,50012,3,24:10:00,\n"
    )
    (gtfs_static_files / "trips.txt").write_text(
        "trip_id,service_id,route_id\nT0019012026-02-19,1,R1\n"
    )

    viaje = GtfsStaticLoader(gtfs_static_files).cargar_viajes()[0]

    assert [(h.orden, h.parada_id, h.llegada, h.salida) for h in viaje.horarios] == [
        (1, "17000", 85800, 85800),
        (2, "50012", 87000, 87000),
    ]
    assert viaje.hora_llegada == time(0, 10)


def test_rango_fechas_sin_dias_de_servicio(gtfs_static_files: Path):
    """Given: un calendario que no circula nunca. When: se pide el rango. Then: ValueError."""
    (gtfs_static_files / "calendar.txt").unlink()
    _calendario(gtfs_static_files, "1,20260220,2")

    with pytest.raises(ValueError, match="ningún día de servicio"):
        GtfsStaticLoader(gtfs_static_files).rango_fechas()


def test_cargar_paradas(gtfs_static_files: Path):
    """Given: tres estaciones. When: se cargan. Then: nombre y coordenadas."""
    paradas = GtfsStaticLoader(gtfs_static_files).cargar_paradas()

    assert len(paradas) == 3
    # El cero inicial se conserva: es un identificador, no un número.
    assert paradas[1].model_dump() == {
        "parada_id": "08001",
        "nombre": "Barcelona Sants",
        "latitud": 41.379,
        "longitud": 2.14,
    }


def test_segundos_gtfs_pasa_de_medianoche():
    """Given: 25:30:15. When: se convierte. Then: no se reduce al día siguiente."""
    assert segundos_gtfs("25:30:15") == 91815
