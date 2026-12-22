"""Tests de las herramientas MCP con la API simulada y un cliente en memoria."""

from collections.abc import Iterator
from datetime import datetime
from typing import Any

import httpx
import pytest
import respx
from mcp import Client

from src.config import ZONA_HORARIA
from src.servidor_mcp import servidor

API = "http://localhost:8080/rest/v1"
AHORA = datetime(2026, 12, 22, 12, 0, tzinfo=ZONA_HORARIA)

PARADAS = [
    {"parada_id": "17000", "nombre": "Madrid-Chamartín", "latitud": 40.47, "longitud": -3.68},
    {"parada_id": "60000", "nombre": "Madrid-Puerta de Atocha", "latitud": 40.4, "longitud": -3.69},
    {"parada_id": "03216", "nombre": "València-Joaquín Sorolla", "latitud": 39.4, "longitud": -0.3},
    {"parada_id": "71801", "nombre": "Barcelona-Sants", "latitud": 41.37, "longitud": 2.14},
]
RUTAS = [
    {
        "route_id": "R1",
        "tipo_servicio": "AVE",
        "origen_nombre": "Madrid-Puerta de Atocha",
        "destino_nombre": "Barcelona-Sants",
    },
    {
        "route_id": "R2",
        "tipo_servicio": "Regional",
        "origen_nombre": "Madrid-Chamartín",
        "destino_nombre": "Ávila",
    },
]


def _tren(numero: str, salida: str, retraso: int | None, **otros: object) -> dict[str, object]:
    """Un tren de tres horas, como lo devuelve `buscar_trenes`. La salida es en UTC."""
    dia, hora = salida.split("T")
    return {
        "codigo_tren": numero,
        "numero": numero,
        "fecha": dia,
        "route_id": "R1",
        "subida": "60000",
        "bajada": "71801",
        "salida": f"{salida}:00+00:00",
        "llegada": f"{dia}T{int(hora[:2]) + 3:02}{hora[2:]}:00+00:00",
        "delay_segundos": retraso,
        "cancelado": False,
        **otros,
    }


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[respx.MockRouter]:
    """API con el catálogo y sin trenes; cada test pone los suyos. Es mediodía del 22."""
    monkeypatch.delenv("API_URL", raising=False)
    monkeypatch.setattr(servidor, "_ahora", lambda: AHORA)
    with respx.mock(base_url=API, assert_all_called=False) as simulada:
        simulada.get("/paradas").respond(json=PARADAS)
        simulada.get("/rutas").respond(json=RUTAS)
        simulada.get("/rpc/buscar_trenes").respond(json={"trenes": [], "tramos": []})
        simulada.get("/rpc/cobertura").respond(json=[])
        yield simulada


def _con_trenes(api: respx.MockRouter, *trenes: dict[str, object]) -> respx.Route:
    return api.get("/rpc/buscar_trenes").respond(json={"trenes": trenes, "tramos": []})


async def _llamar(herramienta: str, **argumentos: object) -> Any:
    """Llama a una herramienta y devuelve sus datos."""
    async with Client(servidor.mcp) as cliente:
        resultado = await cliente.call_tool(herramienta, argumentos)
    assert not resultado.is_error, resultado.content
    return resultado.structured_content


async def _error(herramienta: str, **argumentos: object) -> str:
    """Llama a una herramienta que debe fallar y devuelve lo que lee el agente."""
    async with Client(servidor.mcp) as cliente:
        resultado = await cliente.call_tool(herramienta, argumentos)
    assert resultado.is_error
    return resultado.content[0].text  # type: ignore[union-attr]


# region Qué ve el agente


@pytest.mark.asyncio
async def test_todas_las_herramientas_se_declaran_de_solo_lectura():
    """Given: el servidor. When: se listan. Then: son cinco, con título y de solo lectura."""
    async with Client(servidor.mcp) as cliente:
        herramientas = (await cliente.list_tools()).tools

    assert {h.name for h in herramientas} == {
        "buscar_estaciones",
        "buscar_trenes",
        "consultar_tren",
        "estadisticas_puntualidad",
        "trenes_en_circulacion",
    }
    assert all(h.title and h.annotations and h.annotations.read_only_hint for h in herramientas)


# endregion

# region Estaciones y filtros


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("texto", "esperadas"),
    [
        ("madrid", ["Madrid-Chamartín", "Madrid-Puerta de Atocha"]),
        ("ATOCHA madrid", ["Madrid-Puerta de Atocha"]),
        ("Valencia Joaquin", ["València-Joaquín Sorolla"]),
        ("Lugo", []),
    ],
)
async def test_buscar_estaciones_ignora_tildes_y_orden(
    api: respx.MockRouter, texto: str, esperadas: list[str]
):
    """Given: un nombre a medias. When: se busca. Then: salen las que tienen esas palabras."""
    datos = await _llamar("buscar_estaciones", texto=texto)

    assert [estacion["nombre"] for estacion in datos["result"]] == esperadas


@pytest.mark.asyncio
async def test_buscar_trenes_traduce_los_filtros(api: respx.MockRouter):
    """Given: nombres y un número como en el billete. When: se busca. Then: la API los entiende."""
    ruta = _con_trenes(api, _tren("031621", "2026-12-22T08:00", 600))

    datos = await _llamar(
        "buscar_trenes", origen="puerta de atocha", destino="sants", numero="AVE 03162", tipo="ave"
    )

    assert dict(ruta.calls.last.request.url.params) == {
        "p_desde": "2026-12-22",
        "p_hasta": "2026-12-22",
        "p_origen": "60000",
        "p_destino": "71801",
        "p_numero": "03162",
        "p_tipo": "ave",
    }
    assert datos["trenes"] == [
        {
            "numero": "03162",
            "tipo": "AVE",
            "fecha": "2026-12-22",
            "origen": "Madrid-Puerta de Atocha",
            "destino": "Barcelona-Sants",
            "salida": "2026-12-22T09:00:00+01:00",
            "llegada": "2026-12-22T12:00:00+01:00",
            "estado": "en_marcha",
            "retraso_min": 10.0,
        }
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("argumentos", "pista"),
    [
        ({"origen": "Madrid"}, "Madrid-Chamartín; Madrid-Puerta de Atocha"),
        ({"destino": "Lugo"}, "No hay ninguna estación «Lugo»"),
        ({"tipo": "TALGO"}, "AVE, REGIONAL"),
        ({"numero": "el de las ocho"}, "no es un número de tren"),
        ({"numero": "1234567"}, "no es un número de tren"),
        ({"desde": "2026-12-22", "hasta": "2026-12-21"}, "del revés"),
        ({"desde": "2026-01-01", "hasta": "2026-02-01"}, "Como mucho 31 días"),
    ],
)
async def test_un_argumento_malo_explica_como_corregirlo(
    api: respx.MockRouter, argumentos: dict[str, str], pista: str
):
    """Given: un argumento imposible. When: se busca. Then: el error dice qué hacer."""
    busqueda = _con_trenes(api)

    assert pista in await _error("buscar_trenes", **argumentos)
    assert not busqueda.called


# endregion

# region No saber no es ser puntual


@pytest.mark.asyncio
async def test_el_estado_distingue_lo_que_no_se_sabe(api: respx.MockRouter):
    """Given: trenes de todo tipo. When: se listan. Then: sin datos no es 0 ni «llegado»."""
    _con_trenes(
        api,
        _tren("000001", "2026-12-22T05:00", 0),
        _tren("000002", "2026-12-22T06:00", None),
        _tren("000003", "2026-12-22T07:00", None, cancelado=True),
        _tren("000004", "2026-12-22T08:00", 7200),
        _tren("000005", "2026-12-22T18:00", None),
    )

    datos = await _llamar("buscar_trenes", tipo="AVE")

    assert [(t["estado"], t["retraso_min"]) for t in datos["trenes"]] == [
        ("llegado", 0.0),
        ("sin_datos", None),
        ("cancelado", None),
        ("en_marcha", 120.0),
        ("programado", None),
    ]


@pytest.mark.asyncio
async def test_por_retraso_van_primero_los_peores_y_al_final_los_desconocidos(
    api: respx.MockRouter,
):
    """Given: un límite de dos. When: se ordena por retraso. Then: el total los cuenta todos."""
    _con_trenes(
        api,
        _tren("000001", "2026-12-22T05:00", None),
        _tren("000002", "2026-12-22T06:00", 60),
        _tren("000003", "2026-12-22T07:00", 900),
    )

    datos = await _llamar("buscar_trenes", orden="retraso", limite=2)

    assert [t["retraso_min"] for t in datos["trenes"]] == [15.0, 1.0]
    assert datos["total"] == 3


@pytest.mark.asyncio
async def test_estadisticas_solo_cuentan_los_medidos(api: respx.MockRouter):
    """Given: trenes sin datos, cancelados y por salir. When: se resume. Then: no son puntuales."""
    _con_trenes(
        api,
        _tren("000001", "2026-12-21T05:00", 120),
        _tren("000002", "2026-12-21T06:00", 121),
        _tren("000003", "2026-12-22T06:00", 1800, route_id="R2"),
        _tren("000004", "2026-12-22T06:00", None),
        _tren("000005", "2026-12-22T07:00", None, cancelado=True),
        _tren("000006", "2026-12-22T18:00", 3600),
    )

    datos = await _llamar(
        "estadisticas_puntualidad", desde="2026-12-21", origen="Atocha", agrupar_por="tipo"
    )

    assert datos["trenes_medidos"] == 3
    assert datos["con_retraso"] == 2
    assert datos["pct_con_retraso"] == 66.7
    assert datos["retraso_medio_min"] == 11.3
    assert datos["retraso_mediano_min"] == 2.0
    assert datos["cancelados"] == 1
    assert datos["sin_datos"] == 1
    assert [(g["grupo"], g["trenes_medidos"]) for g in datos["grupos"]] == [
        ("AVE", 2),
        ("REGIONAL", 1),
    ]


@pytest.mark.asyncio
async def test_avisa_de_los_dias_sin_registrar(api: respx.MockRouter):
    """Given: dos días sin ingesta. When: se piden cifras. Then: null y los días, no un 0 %."""
    api.get("/rpc/cobertura").respond(
        json=[
            {"fecha": "2026-12-19", "trenes": 10, "con_datos": 7},
            {"fecha": "2026-12-20", "trenes": 10, "con_datos": 0},
        ]
    )

    datos = await _llamar("estadisticas_puntualidad", desde="2026-12-19", hasta="2026-12-22")

    assert datos["pct_con_retraso"] is None
    # El día 21 no hay nada guardado. El 22 es hoy: aún pueden llegar.
    assert datos["dias_sin_datos"] == ["2026-12-20", "2026-12-21"]
    assert datos["sin_datos"] == 13


# endregion

# region Un tren y los que circulan


@pytest.mark.asyncio
async def test_consultar_tren_da_el_recorrido_y_sus_otros_numeros(api: respx.MockRouter):
    """Given: un número secundario. When: se consulta. Then: sale el tren entero y el principal."""
    _con_trenes(api, _tren("031621", "2026-12-22T08:00", 600) | {"numero": "342621"})
    paso = {"llegada": "2026-12-22T08:00:00+00:00", "salida": "2026-12-22T08:05:00+00:00"}
    detalle = {
        "route_id": "R1",
        "proxima_parada": "71801",
        "horarios": [
            {"parada_id": "60000", "delay_segundos": 300, **paso},
            {"parada_id": "71801", "delay_segundos": None, **paso},
        ],
        "posiciones": [
            {"latitud": 41.0, "longitud": 0.5, "capturado_en": "2026-12-22T10:59:30+00:00"}
        ],
    }
    api.get("/circulaciones", params={"codigo_tren": "eq.031621"}).respond(json=[detalle])
    api.get("/circulaciones", params={"principal": "eq.031621"}).respond(
        json=[{"codigo_tren": "342621"}]
    )

    [tren] = (await _llamar("consultar_tren", numero="34262"))["result"]

    assert (tren["numero"], tren["otros_numeros"]) == ("34262", ["03162"])
    assert tren["proxima_estacion"] == "Barcelona-Sants"
    assert tren["posicion"]["capturado_en"] == "2026-12-22T11:59:30+01:00"
    assert [p["retraso_min"] for p in tren["paradas"]] == [5.0, None]


@pytest.mark.asyncio
async def test_consultar_un_tren_que_no_consta(api: respx.MockRouter):
    """Given: un número sin trenes. When: se consulta. Then: no afirma que no exista."""
    assert "Puede que ese día no circule" in await _error("consultar_tren", numero="99999")


@pytest.mark.asyncio
async def test_trenes_en_circulacion_no_inventa_el_retraso(api: respx.MockRouter):
    """Given: trenes sin datos o fuera del horario. When: se listan. Then: van al final, en null."""

    def vehiculo(codigo: str, circulacion: dict[str, object] | None) -> dict[str, object]:
        return {
            "codigo_tren": codigo,
            "latitud": 40.0,
            "longitud": -3.0,
            "capturado_en": "2026-12-22T10:59:30+00:00",
            "circulaciones": circulacion,
        }

    def circulacion(con_datos: bool, retraso: int) -> dict[str, object]:
        return {
            "route_id": "R1",
            "con_datos": con_datos,
            "delay_segundos": retraso,
            "proxima_parada": None,
        }

    api.get("/posiciones").respond(
        json=[
            vehiculo("000001", None),
            vehiculo("000002", circulacion(False, 0)),
            vehiculo("000003", circulacion(True, 60)),
            vehiculo("000004", circulacion(True, 600)),
        ]
    )

    todos = await _llamar("trenes_en_circulacion")
    ave = await _llamar("trenes_en_circulacion", tipo="AVE", limite=1)

    assert [t["retraso_min"] for t in todos["trenes"]] == [10.0, 1.0, None, None]
    assert (ave["total"], len(ave["trenes"])) == (3, 1)


# endregion

# region API


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("respuesta", "pista"),
    [
        (httpx.Response(429), "Espera 10 segundos"),
        (httpx.Response(500, json={"message": "secreto"}), "periodo más corto"),
        (httpx.ConnectError("http://front/rest/v1"), "periodo más corto"),
    ],
)
async def test_un_fallo_de_la_api_no_enseña_detalles(
    api: respx.MockRouter, respuesta: httpx.Response | httpx.ConnectError, pista: str
):
    """Given: la API falla. When: se busca. Then: el agente sabe qué hacer y nada interno."""
    api.get("/rpc/buscar_trenes").mock(side_effect=[respuesta])

    mensaje = await _error("buscar_trenes")

    assert pista in mensaje
    assert "secreto" not in mensaje and "front" not in mensaje


@pytest.mark.asyncio
async def test_el_catalogo_se_lee_entero(api: respx.MockRouter, monkeypatch: pytest.MonkeyPatch):
    """Given: más estaciones que una página. When: se busca una de la última. Then: aparece."""
    monkeypatch.setattr("src.servidor_mcp.api.FILAS_POR_PAGINA", 3)

    def pagina(peticion: httpx.Request) -> httpx.Response:
        inicio = int(peticion.url.params["offset"])
        return httpx.Response(200, json=PARADAS[inicio : inicio + 3])

    api.get("/paradas").mock(side_effect=pagina)

    datos = await _llamar("buscar_estaciones", texto="sants")

    assert len(datos["result"]) == 1


# endregion
