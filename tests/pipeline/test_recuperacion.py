"""Tests de la importación de capturas antiguas y de la recuperación de huecos."""

import gzip
import json
import os
import subprocess
import time
import zipfile
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest
import respx

from src.config import BASE_DIR
from src.fetchers import FetcherError
from src.models import Actualizacion
from src.pipeline.recuperacion import (
    buscar_capturas,
    cargar_programacion,
    elegir_gtfs,
    importar_capturas,
    instante_captura,
    leer_captura,
    recuperar_huecos,
)
from src.storage import DryRunStorage

FEED = {
    "entity": [{"id": "1", "tripUpdate": {"trip": {"tripId": "0019012026-02-18"}, "delay": 60}}]
}
AHORA = datetime(2026, 2, 20, 12, 0, tzinfo=UTC)
SCRIPT_NUBE = BASE_DIR / "scripts" / "capturar_en_nube.sh"
ARBOL = "https://api.github.com/repos/o/r/git/trees/capturas"
ARCHIVO = "https://raw.githubusercontent.com/o/r/capturas/"


def _guardar(base: Path, ruta: str, contenido: bytes | None = None) -> Path:
    archivo = base / ruta
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_bytes(json.dumps(FEED).encode() if contenido is None else contenido)
    return archivo


class Registro(DryRunStorage):
    """Apunta el instante con el que se aplica cada captura."""

    def __init__(self) -> None:
        super().__init__()
        self.instantes: list[datetime] = []
        self.dias_resumidos: list[date] = []

    def update_delays(self, actualizaciones: Sequence[Actualizacion], ahora: datetime) -> int:
        self.instantes.append(ahora)
        return super().update_delays(actualizaciones, ahora)

    def calcular_retrasos(self, fecha: date) -> int:
        self.dias_resumidos.append(fecha)
        return super().calcular_retrasos(fecha)


# region Capturas en disco


@pytest.mark.parametrize(
    ("ruta", "esperado"),
    [
        ("data/rt/2026-02-18/03-46-39.json", datetime(2026, 2, 18, 3, 46, 39, tzinfo=UTC)),
        ("2026-02-18/03-46-39.json.gz", datetime(2026, 2, 18, 3, 46, 39, tzinfo=UTC)),
        ("gtfs/google_transit_20260218_034639.zip", None),
        ("README.md", None),
    ],
)
def test_instante_captura(ruta: str, esperado: datetime | None):
    """Given: una ruta. When: se interpreta. Then: su instante, o None si no es una captura."""
    assert instante_captura(ruta) == esperado


def test_buscar_capturas_las_ordena_y_filtra(tmp_path: Path):
    """Given: capturas en dos directorios. When: se buscan. Then: en orden y desde el día dado."""
    for ruta in ("a/2026-02-19/08-00-00.json", "b/2026-02-18/09-00-00.json.gz", "a/otro.json"):
        _guardar(tmp_path, ruta)
    _guardar(tmp_path, "a/2026-02-17/08-00-00.json")

    capturas = buscar_capturas([tmp_path / "a", tmp_path / "b"], desde=date(2026, 2, 18))

    assert [c.instante.day for c in capturas] == [18, 19]


@pytest.mark.parametrize("comprimir", [True, False])
def test_leer_captura_comprimida_o_no(comprimir: bool):
    """Given: un feed. When: se lee, comprimido o no. Then: es el mismo."""
    contenido = json.dumps(FEED).encode()

    assert leer_captura(gzip.compress(contenido) if comprimir else contenido) == FEED


def test_importar_capturas_salta_las_ilegibles(tmp_path: Path):
    """Given: tres capturas, una rota. When: se importan. Then: dos, con su propio instante."""
    _guardar(tmp_path, "2026-02-18/09-00-00.json")
    _guardar(tmp_path, "2026-02-18/08-00-00.json")
    _guardar(tmp_path, "2026-02-18/08-30-00.json", b"[]")
    storage = Registro()

    assert importar_capturas(buscar_capturas([tmp_path]), storage) == 2

    assert storage.instantes == [
        datetime(2026, 2, 18, 8, tzinfo=UTC),
        datetime(2026, 2, 18, 9, tzinfo=UTC),
    ]
    assert storage.dias_resumidos == [date(2026, 2, 17), date(2026, 2, 18)]


# endregion

# region Programación


def test_elegir_gtfs_usa_el_publicado_entonces():
    """Given: dos GTFS. When: se pide un día. Then: el último publicado hasta ese día."""
    primero, segundo = Path("google_transit_20260217_202242.zip"), Path("gtfs-2026-02-22.zip")

    assert elegir_gtfs([segundo, primero], date(2026, 2, 21)) == primero
    assert elegir_gtfs([segundo, primero], date(2026, 2, 22)) == segundo
    assert elegir_gtfs([segundo, primero], date(2026, 2, 1)) == primero


def test_elegir_gtfs_sin_fecha_o_sin_archivos():
    """Given: un nombre sin fecha o ningún archivo. When: se elige. Then: ValueError."""
    with pytest.raises(ValueError, match="no lleva fecha"):
        elegir_gtfs([Path("latest.zip")], date(2026, 2, 21))
    with pytest.raises(ValueError, match="No hay ningún GTFS"):
        elegir_gtfs([], date(2026, 2, 21))


def test_cargar_programacion_solo_de_los_dias_con_capturas(tmp_path: Path, gtfs_static_files: Path):
    """Given: capturas de un día. When: se carga la programación. Then: solo ese día."""
    ruta_zip = tmp_path / "google_transit_20260217_000000.zip"
    with zipfile.ZipFile(ruta_zip, "w") as zip_ref:
        for fichero in gtfs_static_files.glob("*.txt"):
            zip_ref.write(fichero, fichero.name)
    _guardar(tmp_path, "2026-02-19/09-00-00.json")
    storage = DryRunStorage()

    total = cargar_programacion(buscar_capturas([tmp_path]), [ruta_zip], storage)

    assert total == 3
    assert [op["operation"] for op in storage.operaciones] == [
        "upsert_rutas",
        "upsert_paradas",
        "cargar_circulaciones",
    ]


# endregion

# region Capturas de la nube


def _simular_nube(nube: respx.MockRouter, *rutas: str) -> None:
    nube.get(ARBOL).mock(
        return_value=httpx.Response(200, json={"tree": [{"path": ruta} for ruta in rutas]})
    )
    for ruta in rutas:
        nube.get(ARCHIVO + ruta).mock(
            return_value=httpx.Response(200, content=gzip.compress(json.dumps(FEED).encode()))
        )


@pytest.mark.asyncio
async def test_recuperar_huecos_aplica_cada_captura_una_vez(tmp_path: Path):
    """Given: capturas nuevas y una de hace meses. When: se recupera dos veces. Then: una sola."""
    storage = Registro()
    with respx.mock(assert_all_called=False) as nube:
        _simular_nube(
            nube,
            "README.md",
            "2025-12-01/08-00-00.json.gz",
            "2026-02-20/08-00-00.json.gz",
            "2026-02-19/08-00-00.json.gz",
        )

        assert await recuperar_huecos("o/r", storage, AHORA, base_path=tmp_path) == 2
        assert await recuperar_huecos("o/r", storage, AHORA, base_path=tmp_path) == 0

    assert storage.instantes == [
        datetime(2026, 2, 19, 8, tzinfo=UTC),
        datetime(2026, 2, 20, 8, tzinfo=UTC),
    ]
    assert storage.dias_resumidos == [date(2026, 2, 18), date(2026, 2, 19), date(2026, 2, 20)]


@pytest.mark.asyncio
async def test_recuperar_huecos_resume_lo_aplicado_aunque_falle_despues(tmp_path: Path):
    """Given: dos capturas y la segunda falla. When: se recupera. Then: resume la primera."""
    storage = Registro()
    rutas = ["2026-02-18/08-00-00.json.gz", "2026-02-20/08-00-00.json.gz"]
    with respx.mock as nube:
        _simular_nube(nube, *rutas)
        nube.get(ARCHIVO + rutas[1]).mock(return_value=httpx.Response(404))

        with pytest.raises(FetcherError):
            await recuperar_huecos("o/r", storage, AHORA, base_path=tmp_path)

    assert storage.dias_resumidos == [date(2026, 2, 17), date(2026, 2, 18)]


@pytest.mark.asyncio
async def test_recuperar_huecos_sin_rama_no_es_un_error(tmp_path: Path):
    """Given: un repositorio sin capturas. When: se recupera. Then: cero."""
    with respx.mock:
        respx.get(ARBOL).mock(return_value=httpx.Response(404))

        assert await recuperar_huecos("o/r", DryRunStorage(), AHORA, base_path=tmp_path) == 0


@pytest.mark.asyncio
async def test_recuperar_huecos_propaga_otros_errores(tmp_path: Path):
    """Given: GitHub rechaza la petición. When: se recupera. Then: FetcherError."""
    with respx.mock:
        respx.get(ARBOL).mock(return_value=httpx.Response(403))

        with pytest.raises(FetcherError):
            await recuperar_huecos("o/r", DryRunStorage(), AHORA, base_path=tmp_path)


# endregion


# region Captura en la nube


def _git(repo: Path, *argumentos: str) -> str:
    orden = ["git", "-C", str(repo), *argumentos]
    return subprocess.run(orden, check=True, capture_output=True, text=True).stdout


def _capturar(tmp_path: Path, *opciones: str) -> subprocess.CompletedProcess[str]:
    entorno = os.environ | {
        "GTFS_RT_URL": (tmp_path / "feed.json").as_uri(),
        "GTFS_STATIC_URL": (tmp_path / "gtfs.zip").as_uri(),
    }
    orden = [str(SCRIPT_NUBE), (tmp_path / "remoto").as_uri(), *opciones]
    return subprocess.run(orden, env=entorno, capture_output=True, text=True, check=False)


@pytest.fixture
def remoto(tmp_path: Path) -> Path:
    """Repositorio vacío, con un feed y un GTFS que capturar al lado."""
    repo = tmp_path / "remoto"
    subprocess.run(["git", "init", "--quiet", "--bare", str(repo)], check=True)
    _git(repo, "config", "uploadpack.allowFilter", "true")
    (tmp_path / "feed.json").write_text(json.dumps({"header": {"timestamp": "1"}} | FEED))
    with zipfile.ZipFile(tmp_path / "gtfs.zip", "w") as zf:
        zf.writestr("routes.txt", "route_id\n")
    return repo


def test_la_captura_en_la_nube_se_acumula_en_su_rama(tmp_path: Path, remoto: Path):
    """Given una rama sin crear, When se captura dos veces, Then guarda dos feeds y un GTFS."""
    for _ in range(2):
        resultado = _capturar(tmp_path)
        assert resultado.returncode == 0, resultado.stderr
        time.sleep(1.1)  # El nombre de la captura tiene resolución de segundos.

    archivos = _git(remoto, "ls-tree", "-r", "--name-only", "capturas").split()
    capturas = [ruta for ruta in archivos if instante_captura(ruta)]
    assert len(capturas) == 2
    assert len([ruta for ruta in archivos if ruta.startswith("gtfs/google_transit_")]) == 1
    contenido = subprocess.run(
        ["git", "-C", str(remoto), "show", f"capturas:{capturas[0]}"],
        check=True,
        capture_output=True,
    ).stdout
    assert leer_captura(contenido)["entity"] == FEED["entity"]


def test_la_captura_en_la_nube_no_guarda_una_pagina_de_error(tmp_path: Path, remoto: Path):
    """Given una respuesta que no es un feed, When se captura, Then falla sin crear la rama."""
    (tmp_path / "feed.json").write_text("<html>Mantenimiento</html>")

    assert _capturar(tmp_path).returncode != 0
    assert _git(remoto, "branch", "--list") == ""


def test_el_ensayo_de_la_captura_en_la_nube_no_escribe(tmp_path: Path, remoto: Path):
    """Given la opción --dry-run, When se captura, Then no crea la rama."""
    assert _capturar(tmp_path, "--dry-run").returncode == 0
    assert _git(remoto, "branch", "--list") == ""


# endregion
