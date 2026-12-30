"""Tests del histórico publicado: qué días se guardan y si se pueden volver a cargar."""

import tarfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest
import respx

from src.storage.historico import (
    TABLAS,
    cargar_pendientes,
    dias_publicados,
    guardar_pendientes,
    leer_csv,
)
from tests.storage.conftest import Conexion

API = "https://web.example/rest/v1"
GITHUB = "https://github.example/"
AHORA = datetime(2026, 12, 23, 7, 23, tzinfo=UTC)

#: Como los devuelve PostgREST: sin salto de línea al final, sin comillas si es nulo y con ellas si
#: es un texto vacío. Son de un día antiguo: con una columna que ya no existe, sin las que llegaron
#: después y con el retraso a 0 de un tren que faltó en el feed (ADR-026).
CSV = {
    "rutas": 'route_id,tipo_servicio,origen_nombre,destino_nombre\nR1,AVE,"Uno, dos",""',
    "paradas": "parada_id,nombre,latitud,longitud\n17000,València,39.4669305,-0.3772239",
    "circulaciones": (
        "trip_id,codigo_tren,fecha,route_id,hora_salida,hora_llegada,delay_segundos,"
        "ausente_desde,proxima_parada,con_datos\n"
        "T{dia},000011,{dia},R1,23:00:00,01:00:00,0,,17000,t"
    ),
    "horarios": (
        "codigo_tren,fecha,orden,parada_id,llegada,salida,delay_segundos\n"
        '000011,{dia},1,17000,"{dia} 22:00:00+00","{dia} 22:01:00+00",'
    ),
    "observaciones": (
        "codigo_tren,fecha,capturado_en,parada_id,delay_segundos\n"
        '000011,{dia},"{dia} 21:00:00+00",17000,-33720\n'
        '000011,{dia},"{dia} 22:00:14.767206+00",17000,300'
    ),
}


def _pagina(rango: str, cuerpo: str) -> httpx.Response:
    return httpx.Response(206, headers={"Content-Range": rango}, text=cuerpo)


@pytest.fixture
def simular_api(respx_mock: respx.MockRouter) -> Callable[..., None]:
    """API pública con los mismos datos cada día. Los de `cambios` sustituyen a los de `CSV`."""

    def simular(*con_datos: str, **cambios: str) -> None:
        tablas = (
            {
                "ultima_hora": "vehiculo-1",
                "cobertura": "\n".join(["fecha", *con_datos]),
            }
            | CSV
            | cambios
        )

        def responder(peticion: httpx.Request) -> httpx.Response:
            tabla = peticion.url.path.rpartition("/")[2]
            dia = peticion.url.params.get("fecha", "").removeprefix("eq.")
            if desde := peticion.url.params.get("capturado_en"):
                assert desde == "gte.2026-12-23T06:23:00Z"
                assert tabla == "posiciones"
                return httpx.Response(
                    200,
                    json=[{"vehiculo_id": tablas["ultima_hora"]}] if tablas["ultima_hora"] else [],
                )
            if tabla == "cobertura":
                assert peticion.url.params["p_hasta"] == "2026-12-22"
                assert "con_datos" not in peticion.url.params
            return _pagina("0-0/1" if tablas[tabla] else "*/0", tablas[tabla].replace("{dia}", dia))

        respx_mock.get(url__startswith=API).mock(side_effect=responder)

    return simular


# region Lectura


@respx.mock
def test_leer_csv_junta_las_paginas():
    """Given: más filas de las que caben en una respuesta. When: se lee. Then: están todas."""
    ruta = respx.get(f"{API}/rutas").mock(
        side_effect=[
            _pagina("0-1/3", 'route_id,nombre\nA,"Uno, dos"\nB,'),
            _pagina("2-2/3", "route_id,nombre\nC,Tres"),
        ]
    )

    contenido = leer_csv(f"{API}/rutas?order=route_id")

    assert contenido == b'route_id,nombre\nA,"Uno, dos"\nB,\nC,Tres\n'
    assert [llamada.request.url.params["offset"] for llamada in ruta.calls] == ["0", "2"]


@respx.mock
def test_leer_csv_si_cambian_las_filas_falla():
    """Given: una tabla que crece entre dos páginas. When: se lee. Then: no se da por buena."""
    respx.get(f"{API}/rutas").mock(
        side_effect=[_pagina("0-0/2", "route_id\nA"), _pagina("1-1/3", "route_id\nA")]
    )

    with pytest.raises(ValueError, match="han cambiado"):
        leer_csv(f"{API}/rutas?order=route_id")


@respx.mock
def test_dias_publicados_solo_cuenta_los_subidos_enteros():
    """Given: una subida cortada y otra release. When: se listan los días. Then: no cuentan."""

    def archivo(nombre: str, estado: str = "uploaded") -> dict[str, str]:
        return {"name": nombre, "state": estado, "browser_download_url": GITHUB + nombre}

    ruta = respx.get("https://api.github.com/repos/propietario/repo/releases").respond(
        json=[
            {
                "tag_name": "datos-2026-12",
                "assets": [archivo("2026-12-22.tar.xz"), archivo("2026-12-23.tar.xz", "starter")],
            },
            {"tag_name": "v1.0", "assets": [archivo("open-tren.tar.xz")]},
        ]
    )

    publicados = dias_publicados("propietario/repo", "clave")

    assert publicados == {date(2026, 12, 22): f"{GITHUB}2026-12-22.tar.xz"}
    assert ruta.calls.last.request.headers["Authorization"] == "Bearer clave"


# endregion


def test_guardar_solo_los_dias_sin_publicar(tmp_path: Path, simular_api: Callable[..., None]):
    """Given: tres días y uno publicado. When: se guarda. Then: solo los otros dos, enteros."""
    simular_api("2026-03-13", "2026-12-21", "2026-12-22")

    assert guardar_pendientes(API, {date(2026, 12, 21)}, tmp_path, AHORA) == 2

    guardados = sorted(ruta.relative_to(tmp_path).as_posix() for ruta in tmp_path.rglob("*.xz"))
    assert guardados == ["2026-03/2026-03-13.tar.xz", "2026-12/2026-12-22.tar.xz"]
    with tarfile.open(tmp_path / guardados[1]) as archivo:
        assert archivo.getnames() == [*(f"{tabla}.csv" for tabla in TABLAS), "LEEME.txt"]
        aviso = archivo.extractfile("LEEME.txt")
        assert aviso is not None
        assert "Origen de los datos: Renfe Operadora" in aviso.read().decode()


@pytest.mark.parametrize(
    ("dias", "cambios", "aviso"),
    [
        (["2026-12-22"], {"ultima_hora": ""}, "última hora"),
        (["2026-12-21"], {}, "ayer, 2026-12-22"),
        (["2026-12-21", "2026-12-22"], {"horarios": ""}, "no hay horarios del 2026-12-21"),
    ],
    ids=["recogida parada", "falta ayer", "tabla vacía"],
)
def test_guardar_avisa_si_falta_algo(
    tmp_path: Path,
    simular_api: Callable[..., None],
    dias: list[str],
    cambios: dict[str, str],
    aviso: str,
):
    """Given: datos incompletos. When: se guarda. Then: falla, que es lo que manda el correo."""
    simular_api(*dias, **cambios)

    with pytest.raises(ValueError, match=aviso):
        guardar_pendientes(API, set(), tmp_path, AHORA)


@respx.mock
def test_de_madrugada_no_se_guarda_nada(tmp_path: Path):
    """Given: GitHub la lanza con horas de retraso, a las 00:20. When: se guarda. Then: espera."""
    medianoche_pasada = datetime(2026, 12, 22, 23, 20, tzinfo=UTC)

    assert guardar_pendientes(API, set(), tmp_path, medianoche_pasada) == 0


def test_lo_guardado_se_carga_igual_y_una_sola_vez(
    conn: Conexion,
    tmp_path: Path,
    simular_api: Callable[..., None],
    respx_mock: respx.MockRouter,
):
    """Given: dos días antiguos. When: se cargan dos veces. Then: entran con las reglas de ahora."""
    simular_api("2026-12-21", "2026-12-22")
    guardar_pendientes(API, set(), tmp_path, AHORA)
    publicados: dict[date, str] = {}
    for ruta in tmp_path.rglob("*.xz"):
        url = GITHUB + ruta.name
        publicados[date.fromisoformat(ruta.name.removesuffix(".tar.xz"))] = url
        respx_mock.get(url).respond(content=ruta.read_bytes())

    assert cargar_pendientes(publicados, conn) == 2
    assert cargar_pendientes(publicados, conn) == 0

    assert conn.execute("select origen_nombre, destino_nombre from rutas").fetchall() == [
        ("Uno, dos", "")
    ]
    trenes = "select fecha, delay_segundos, con_datos from circulaciones order by 1"
    assert conn.execute(trenes).fetchall() == [
        (date(2026, 12, 21), 300, True),
        (date(2026, 12, 22), 300, True),
    ]
    paso = conn.execute(
        "select capturado_en, h.delay_segundos from observaciones join horarios h"
        " using (codigo_tren, fecha) where fecha = '2026-12-22'"
    ).fetchone()
    assert paso == (datetime(2026, 12, 22, 22, 0, 14, 767206, tzinfo=UTC), 300)


def test_un_dia_sin_retrasos_se_guarda_y_se_recupera(
    conn: Conexion,
    tmp_path: Path,
    simular_api: Callable[..., None],
    respx_mock: respx.MockRouter,
):
    """Given: horarios y posiciones, sin retrasos. When: se copia. Then: vuelve como sin datos."""
    dia = date(2026, 12, 22)
    simular_api(
        str(dia), observaciones="", circulaciones=CSV["circulaciones"].removesuffix("t") + "f"
    )
    assert guardar_pendientes(API, set(), tmp_path, AHORA) == 1
    ruta = tmp_path / "2026-12" / f"{dia}.tar.xz"
    url = GITHUB + ruta.name
    respx_mock.get(url).respond(content=ruta.read_bytes())

    assert cargar_pendientes({dia: url}, conn) == 1
    assert conn.execute("select delay_segundos, con_datos from circulaciones").fetchall() == [
        (0, False)
    ]
    assert conn.execute("select count(*) from observaciones").fetchone() == (0,)


def test_se_guardan_todas_las_tablas(conn: Conexion):
    """Given: el esquema actual. When: se compara. Then: solo faltan las posiciones."""
    filas = conn.execute("select tablename from pg_tables where schemaname = 'public'").fetchall()

    assert {tabla for (tabla,) in filas} - {"posiciones"} == set(TABLAS)
