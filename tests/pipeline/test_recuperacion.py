"""Tests de la importación de capturas antiguas y de la recuperación de huecos."""

import gzip
import json
import os
import subprocess
import time
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from unittest.mock import create_autospec

import httpx
import pytest
import respx

from src.config import RAIZ
from src.pipeline import recuperacion
from src.pipeline.recuperacion import (
    buscar_capturas,
    cargar_programacion,
    elegir_gtfs,
    importar_capturas,
    instante_captura,
    leer_captura,
    recuperar_huecos,
)
from src.storage.almacen import Almacen

FEED = {
    "entity": [{"id": "1", "tripUpdate": {"trip": {"tripId": "0019012026-02-18"}, "delay": 60}}]
}
AHORA = datetime(2026, 2, 20, 12, 0, tzinfo=UTC)
SCRIPT_NUBE = RAIZ / "scripts" / "capturar_en_nube.sh"
ARBOL = "https://api.github.com/repos/o/r/git/trees/capturas"
ARCHIVO = "https://raw.githubusercontent.com/o/r/capturas/"


@pytest.fixture
def almacen() -> Any:
    """Base de mentira que solo admite las llamadas de la de verdad."""
    return create_autospec(Almacen, instance=True)


def _guardar(base: Path, ruta: str, contenido: bytes | None = None) -> Path:
    archivo = base / ruta
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_bytes(json.dumps(FEED).encode() if contenido is None else contenido)
    return archivo


def _aplicadas(almacen: Any) -> list[datetime]:
    """Instantes con los que se han aplicado las capturas."""
    return [llamada.args[1] for llamada in almacen.actualizar_retrasos.call_args_list]


def _dias_calculados(almacen: Any) -> list[int]:
    return [llamada.args[0].day for llamada in almacen.calcular_retrasos.call_args_list]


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
    """Given: capturas en dos carpetas. When: se buscan. Then: en orden y desde el día dado."""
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


def test_importar_capturas_salta_las_ilegibles(tmp_path: Path, almacen: Any):
    """Given: tres capturas, una rota. When: se importan. Then: dos, con su propio instante."""
    _guardar(tmp_path, "2026-02-18/09-00-00.json")
    _guardar(tmp_path, "2026-02-18/08-00-00.json")
    _guardar(tmp_path, "2026-02-18/08-30-00.json", b"[]")

    assert importar_capturas(buscar_capturas([tmp_path]), almacen) == 2

    assert _aplicadas(almacen) == [datetime(2026, 2, 18, hora, tzinfo=UTC) for hora in (8, 9)]
    assert _dias_calculados(almacen) == [17, 18]


# endregion

# region Programación


def test_elegir_gtfs_usa_el_publicado_entonces():
    """Given: dos GTFS. When: se pide un día. Then: el último publicado hasta ese día."""
    primero, segundo = Path("google_transit_20260217_202242.zip"), Path("gtfs-2026-02-22.zip")

    assert elegir_gtfs([segundo, primero], date(2026, 2, 21)) == primero
    assert elegir_gtfs([segundo, primero], date(2026, 2, 22)) == segundo
    assert elegir_gtfs([segundo, primero], date(2026, 2, 1)) == primero


def test_elegir_gtfs_sin_fecha_en_el_nombre():
    """Given: un archivo que no dice de cuándo es. When: se elige. Then: ValueError."""
    with pytest.raises(ValueError, match="no lleva fecha"):
        elegir_gtfs([Path("latest.zip")], date(2026, 2, 21))


def test_cargar_programacion_solo_de_los_dias_con_capturas(
    tmp_path: Path, crear_gtfs: Callable[..., Path], almacen: Any
):
    """Given: dos días y un GTFS para cada uno. When: se carga. Then: a cada día, el suyo."""
    gtfs = [crear_gtfs(f"google_transit_{dia}_010000.zip") for dia in (20260217, 20260220)]
    for dia in ("2026-02-19", "2026-02-20"):
        _guardar(tmp_path, f"{dia}/09-00-00.json")

    cargar_programacion(buscar_capturas([tmp_path]), gtfs, almacen)

    cargados = [llamada.args[0].viajes for llamada in almacen.cargar_gtfs.call_args_list]
    assert [{viaje.fecha.day for viaje in viajes} for viajes in cargados] == [{19}, {20}]


# endregion

# region Capturas de la nube


@pytest.fixture
def carpeta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Carpeta donde se apuntan las capturas ya aplicadas."""
    monkeypatch.setattr(recuperacion, "RAW_DATA_DIR", tmp_path)
    return tmp_path


def _simular_nube(*rutas: str, ajenas: tuple[str, ...] = ()) -> None:
    """Rama con unas capturas. Pedir una de las rutas `ajenas` hace fallar el test."""
    respx.get(ARBOL).respond(json={"tree": [{"path": ruta} for ruta in (*ajenas, *rutas)]})
    for ruta in rutas:
        respx.get(ARCHIVO + ruta).respond(content=gzip.compress(json.dumps(FEED).encode()))


@pytest.mark.usefixtures("carpeta")
@respx.mock
def test_recuperar_huecos_aplica_cada_captura_una_vez(almacen: Any):
    """Given: capturas nuevas y una de hace meses. When: se recupera dos veces. Then: una sola."""
    _simular_nube(
        "2026-02-20/08-00-00.json.gz",
        "2026-02-19/08-00-00.json.gz",
        ajenas=("README.md", "2025-12-01/08-00-00.json.gz"),
    )

    assert recuperar_huecos("o/r", almacen, AHORA) == 2
    assert recuperar_huecos("o/r", almacen, AHORA) == 0

    assert _aplicadas(almacen) == [datetime(2026, 2, dia, 8, tzinfo=UTC) for dia in (19, 20)]
    assert _dias_calculados(almacen) == [18, 19, 20]


@pytest.mark.usefixtures("carpeta")
@respx.mock
def test_recuperar_huecos_calcula_lo_aplicado_aunque_falle_despues(almacen: Any):
    """Given: dos capturas y la segunda falla. When: se recupera. Then: calcula la primera."""
    rutas = ["2026-02-18/08-00-00.json.gz", "2026-02-20/08-00-00.json.gz"]
    _simular_nube(*rutas)
    respx.get(ARCHIVO + rutas[1]).respond(404)

    with pytest.raises(httpx.HTTPStatusError):
        recuperar_huecos("o/r", almacen, AHORA)

    assert _dias_calculados(almacen) == [17, 18]


@pytest.mark.usefixtures("carpeta")
@respx.mock
def test_recuperar_huecos_una_captura_ilegible_no_bloquea(almacen: Any):
    """Given: una captura rota y otra buena. When: se recupera dos veces. Then: una y ninguna."""
    rutas = ["2026-02-18/08-00-00.json.gz", "2026-02-20/08-00-00.json.gz"]
    _simular_nube(*rutas)
    respx.get(ARCHIVO + rutas[0]).respond(content=b"<html>")

    assert recuperar_huecos("o/r", almacen, AHORA) == 1
    assert recuperar_huecos("o/r", almacen, AHORA) == 0


@respx.mock
def test_recuperar_huecos_sin_rama_no_es_un_error(almacen: Any):
    """Given: un repositorio sin capturas. When: se recupera. Then: cero."""
    respx.get(ARBOL).respond(404)

    assert recuperar_huecos("o/r", almacen, AHORA) == 0


@respx.mock
def test_recuperar_huecos_propaga_otros_errores(almacen: Any):
    """Given: GitHub rechaza la petición. When: se recupera. Then: falla."""
    respx.get(ARBOL).respond(403)

    with pytest.raises(httpx.HTTPStatusError):
        recuperar_huecos("o/r", almacen, AHORA)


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
    for espera in (0, 1.1):  # El nombre de la captura tiene resolución de segundos.
        time.sleep(espera)
        resultado = _capturar(tmp_path)
        assert resultado.returncode == 0, resultado.stderr

    archivos = _git(remoto, "ls-tree", "-r", "--name-only", "capturas").split()
    capturas = [ruta for ruta in archivos if instante_captura(ruta)]
    assert len(capturas) == 2
    assert len([ruta for ruta in archivos if ruta.startswith("gtfs/google_transit_")]) == 1
    aviso = _git(remoto, "show", "capturas:README.md")
    assert "Origen de los datos: Renfe Operadora" in aviso
    assert "https://creativecommons.org/licenses/by/4.0/deed.es" in aviso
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
