"""Tests de la captura de avisos y de la carga del GTFS estático (pipeline)."""

import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import respx

from src.config import AVISOS_URL, GTFS_STATIC_URL
from src.pipeline import avisos as modulo_avisos
from src.pipeline import gtfs_estatico as modulo
from src.storage import DryRunStorage

AVISOS = [{"id": "aviso1", "title": "Obras en vía"}]


@pytest.mark.asyncio
async def test_capturar_avisos_guarda_snapshot(tmp_path: Path):
    """Given: la API devuelve avisos. When: se capturan. Then: hay un snapshot JSON."""
    with respx.mock:
        respx.get(AVISOS_URL).mock(return_value=httpx.Response(200, json=AVISOS))

        snapshot = await modulo_avisos.capturar_avisos(base_path=tmp_path)

    assert snapshot.exists()
    assert snapshot.parent.parent.name == "avisos"


# region GTFS estático


def _zip_gtfs(destino: Path, gtfs_dir: Path) -> Path:
    with zipfile.ZipFile(destino, "w") as zip_ref:
        for fichero in gtfs_dir.glob("*.txt"):
            zip_ref.write(fichero, fichero.name)
    return destino


def test_extraer_gtfs_descomprime_el_feed(tmp_path: Path, gtfs_static_files: Path):
    """Given: un ZIP del feed. When: se extrae. Then: aparecen los .txt en el directorio."""
    zip_path = _zip_gtfs(tmp_path / "feed.zip", gtfs_static_files)

    directorio = modulo.extraer_gtfs(zip_path, tmp_path / "salida")

    assert (directorio / "trips.txt").exists()
    assert directorio == tmp_path / "salida" / modulo.DIRECTORIO_EXTRACCION


def test_extraer_gtfs_zip_inexistente_lanza_error(tmp_path: Path):
    """Given: un ZIP que no existe. When: se extrae. Then: FileNotFoundError."""
    with pytest.raises(FileNotFoundError, match="Snapshot de GTFS no encontrado"):
        modulo.extraer_gtfs(tmp_path / "no.zip", tmp_path)


def test_guardar_gtfs_guarda_zip_con_fecha(tmp_path: Path, gtfs_static_files: Path):
    """Given: los bytes de un ZIP. When: se guarda. Then: ZIP con fecha y extracción."""
    zip_path = _zip_gtfs(tmp_path / "tmp.zip", gtfs_static_files)
    contenido = zip_path.read_bytes()
    zip_path.unlink()

    directorio = modulo.guardar_gtfs(contenido, datetime(2026, 2, 20, 3, 4, 5), tmp_path)

    assert (tmp_path / "google_transit_20260220_030405.zip").exists()
    assert (directorio / "trips.txt").exists()


@pytest.mark.asyncio
async def test_descargar_gtfs_pide_el_zip(tmp_path: Path, gtfs_static_files: Path):
    """Given: la API devuelve el ZIP. When: se descarga. Then: se guarda y extrae."""
    contenido = _zip_gtfs(tmp_path / "tmp.zip", gtfs_static_files).read_bytes()
    (tmp_path / "tmp.zip").unlink()
    with respx.mock:
        respx.get(GTFS_STATIC_URL).mock(return_value=httpx.Response(200, content=contenido))

        directorio = await modulo.descargar_gtfs(output_dir=tmp_path)

    assert (directorio / "routes.txt").exists()


def test_cargar_gtfs_incremental_filtra_por_fecha(gtfs_static_files: Path):
    """Given: viajes del 19 de febrero. When: se carga desde el 19. Then: 2 rutas y 3 viajes."""
    storage = DryRunStorage()

    rutas, viajes = modulo.cargar_gtfs_incremental(
        gtfs_static_files, storage, fecha_inicio=date(2026, 2, 19), dias_futuros=0
    )

    assert (rutas, viajes) == (2, 3)
    assert [op["operation"] for op in storage.operaciones] == [
        "upsert_rutas",
        "upsert_paradas",
        "cargar_circulaciones",
    ]


def test_cargar_gtfs_incremental_fuera_de_rango_no_carga_viajes(gtfs_static_files: Path):
    """Given: viajes de febrero. When: se carga desde marzo. Then: rutas sí, viajes no."""
    storage = DryRunStorage()

    rutas, viajes = modulo.cargar_gtfs_incremental(
        gtfs_static_files, storage, fecha_inicio=date(2026, 3, 1), dias_futuros=7
    )

    assert (rutas, viajes) == (2, 0)


def test_cargar_gtfs_incremental_incluye_viajes_con_trip_id_anterior(gtfs_static_files: Path):
    """Given: trip_id del 19 que también circulan el 20. When: se carga el 20. Then: están."""
    storage = DryRunStorage()

    _rutas, viajes = modulo.cargar_gtfs_incremental(
        gtfs_static_files, storage, fecha_inicio=date(2026, 2, 20), dias_futuros=7
    )

    assert viajes == 3


def test_cargar_gtfs_incremental_empieza_hoy(gtfs_static_files: Path):
    """Given: sin fecha de inicio y un servicio de hoy. When: se carga. Then: lo incluye."""
    hoy = datetime.now(modulo.ZONA_HORARIA).date()
    fechas = [hoy - timedelta(days=1), hoy]
    (gtfs_static_files / "calendar_dates.txt").write_text(
        "service_id,date,exception_type\n" + "".join(f"1,{f:%Y%m%d},1\n" for f in fechas)
    )

    _rutas, viajes = modulo.cargar_gtfs_incremental(gtfs_static_files, DryRunStorage())

    assert viajes == 3


def test_cargar_gtfs_completo_carga_todo(gtfs_static_files: Path):
    """Given: 3 viajes que circulan 2 días. When: carga completa. Then: 6 circulaciones."""
    storage = DryRunStorage()

    assert modulo.cargar_gtfs_completo(gtfs_static_files, storage) == (2, 6)


def test_loader_acepta_un_zip(gtfs_static_files: Path, tmp_path: Path):
    """Given: el feed en un ZIP. When: se lee. Then: carga los mismos viajes."""
    from src.processors.gtfs_static import GtfsStaticLoader

    zip_path = _zip_gtfs(tmp_path / "feed.zip", gtfs_static_files)

    assert len(GtfsStaticLoader(zip_path).cargar_viajes()) == 6


# endregion
