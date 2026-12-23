"""Tests del histórico publicado: qué días se guardan y si se pueden volver a cargar."""

import tarfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import override

import pytest

from src.fetchers import HistoricoFetcher
from src.storage.historico import TABLAS, cargar_pendientes, guardar_pendientes, main
from tests.storage.conftest import Conexion

API = "https://web.example/rest/v1"
AHORA = datetime(2026, 12, 23, 7, 23, tzinfo=UTC)

#: Como los devuelve PostgREST: sin comillas es nulo y entre comillas, texto vacío.
CSV = {
    "rutas": 'route_id,tipo_servicio,origen_nombre,destino_nombre\nR1,AVE,"Uno, dos",""\n',
    "paradas": "parada_id,nombre,latitud,longitud\n17000,València,39.4669305,-0.3772239\n",
    "circulaciones": (
        "trip_id,codigo_tren,fecha,route_id,hora_salida,hora_llegada,delay_segundos,"
        "ausente_desde,proxima_parada,con_datos\n"
        "T{dia},000011,{dia},R1,23:00:00,01:00:00,300,,17000,t\n"
    ),
    "horarios": (
        "codigo_tren,fecha,orden,parada_id,llegada,salida,delay_segundos\n"
        '000011,{dia},1,17000,"{dia} 22:00:00+00","{dia} 22:01:00+00",\n'
    ),
    "observaciones": (
        "codigo_tren,fecha,capturado_en,parada_id,delay_segundos\n"
        '000011,{dia},"{dia} 22:00:14.767206+00",17000,300\n'
    ),
}


class HistoricoFalso(HistoricoFetcher):
    """La API y las releases en memoria. Las direcciones de los días son rutas en disco."""

    def __init__(self, con_datos: list[str], publicados: dict[date, str]) -> None:
        super().__init__("test", "propietario/repo")
        self.con_datos = con_datos
        self.dias = publicados
        self.csv = dict(CSV)
        self.activa = True

    @override
    async def publicados(self) -> dict[date, str]:
        return self.dias

    @override
    async def descargar(self, url: str) -> bytes:
        return Path(url).read_bytes()

    @override
    async def leer_csv(self, consulta: str) -> bytes:
        if "capturado_en=gte.2026-12-23T06:23:00Z" in consulta:
            return b"codigo_tren\n000011\n" if self.activa else b""
        if "/rpc/cobertura" in consulta:
            assert "p_hasta=2026-12-22&" in consulta
            return "\n".join(["fecha", *self.con_datos, ""]).encode()
        tabla, _, filtro = consulta.removeprefix(f"{API}/").partition("?")
        dia = filtro.partition("eq.")[2][:10]
        return self.csv[tabla].replace("{dia}", dia).encode()


@pytest.mark.asyncio
async def test_guardar_solo_los_dias_sin_publicar(tmp_path: Path):
    """Given: tres días y uno publicado. When: se guarda. Then: solo los otros dos, enteros."""
    fetcher = HistoricoFalso(
        ["2026-03-13", "2026-12-21", "2026-12-22"], {date(2026, 12, 21): "ya está"}
    )

    assert await guardar_pendientes(fetcher, API, tmp_path, AHORA) == 2

    guardados = sorted(ruta.relative_to(tmp_path).as_posix() for ruta in tmp_path.rglob("*.xz"))
    assert guardados == ["2026-03/2026-03-13.tar.xz", "2026-12/2026-12-22.tar.xz"]
    with tarfile.open(tmp_path / guardados[1]) as archivo:
        assert archivo.getnames() == [f"{tabla}.csv" for tabla in TABLAS]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("problema", "aviso"),
    [
        ("parada", "última hora"),
        ("sin ayer", "ayer, 2026-12-22"),
        ("tabla vacía", "no hay horarios del 2026-12-21"),
    ],
)
async def test_guardar_avisa_si_falta_algo(tmp_path: Path, problema: str, aviso: str):
    """Given: datos incompletos. When: se guarda. Then: falla, que es lo que manda el correo."""
    fetcher = HistoricoFalso(["2026-12-21", "2026-12-22"], {})
    if problema == "parada":
        fetcher.activa = False
    elif problema == "sin ayer":
        fetcher.con_datos.pop()
    else:
        fetcher.csv["horarios"] = ""

    with pytest.raises(ValueError, match=aviso):
        await guardar_pendientes(fetcher, API, tmp_path, AHORA)


@pytest.mark.asyncio
async def test_lo_guardado_se_carga_igual_y_una_sola_vez(conn: Conexion, tmp_path: Path):
    """Given: dos días guardados. When: se cargan dos veces. Then: vuelven como eran."""
    dias = ["2026-12-21", "2026-12-22"]
    await guardar_pendientes(HistoricoFalso(dias, {}), API, tmp_path, AHORA)
    publicados = {
        date.fromisoformat(dia): str(tmp_path / "2026-12" / f"{dia}.tar.xz") for dia in dias
    }
    fetcher = HistoricoFalso([], publicados)

    assert await cargar_pendientes(fetcher, conn) == 2
    assert await cargar_pendientes(fetcher, conn) == 0

    assert conn.execute("select origen_nombre, destino_nombre from rutas").fetchall() == [
        ("Uno, dos", "")
    ]
    trenes = "select fecha, delay_segundos, con_datos, ausente_desde from circulaciones order by 1"
    assert conn.execute(trenes).fetchall() == [
        (date(2026, 12, 21), 300, True, None),
        (date(2026, 12, 22), 300, True, None),
    ]
    paso = conn.execute(
        "select capturado_en, h.delay_segundos from observaciones join horarios h"
        " using (codigo_tren, fecha) where fecha = '2026-12-22'"
    ).fetchone()
    assert paso == (datetime(2026, 12, 22, 22, 0, 14, 767206, tzinfo=UTC), None)


def test_se_guardan_todas_las_tablas(conn: Conexion):
    """Given: el esquema actual. When: se compara. Then: solo faltan las posiciones."""
    filas = conn.execute("select tablename from pg_tables where schemaname = 'public'").fetchall()

    assert {tabla for (tabla,) in filas} - {"posiciones"} == set(TABLAS)


@pytest.mark.parametrize(
    ("argumentos", "variable"), [([], "DATABASE_URL"), (["--guardar", "copia"], "API_URL")]
)
def test_main_sin_variable_devuelve_dos(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argumentos: list[str],
    variable: str,
):
    """Given: sin la dirección que necesita. When: se ejecuta. Then: avisa y devuelve 2."""
    monkeypatch.delenv(variable, raising=False)

    assert main(argumentos) == 2
    assert variable in capsys.readouterr().err
