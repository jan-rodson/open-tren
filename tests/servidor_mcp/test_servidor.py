"""Tests de las herramientas MCP con la API simulada y un cliente en memoria."""

import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from mcp import Client

from src.config import ZONA_HORARIA
from src.servidor_mcp import servidor

FRONTEND = Path(__file__).parent.parent.parent / "frontend"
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


async def _abrir(direccion: str, **cabeceras: str) -> httpx.Response:
    """Abre una página del servidor con las cabeceras que añade nginx."""
    app = servidor.mcp.streamable_http_app(stateless_http=True, json_response=True)
    async with (
        servidor.mcp.session_manager.run(),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app), base_url="http://localhost:8080"
        ) as web,
    ):
        return await web.get(direccion, headers=cabeceras)


async def _error(herramienta: str, **argumentos: object) -> str:
    """Llama a una herramienta que debe fallar y devuelve lo que lee el agente."""
    async with Client(servidor.mcp) as cliente:
        resultado = await cliente.call_tool(herramienta, argumentos)
    assert resultado.is_error
    return resultado.content[0].text  # type: ignore[union-attr]


# region Qué ve el agente


async def test_todas_las_herramientas_se_declaran_de_solo_lectura():
    """Given: el servidor. When: se listan. Then: son siete, con título y de solo lectura."""
    async with Client(servidor.mcp) as cliente:
        herramientas = (await cliente.list_tools()).tools

    assert {h.name for h in herramientas} == {
        "buscar_estaciones",
        "buscar_trenes",
        "consultar_tren",
        "estadisticas_puntualidad",
        "grafico_puntualidad",
        "grafico_tren",
        "trenes_en_circulacion",
    }
    assert all(h.title and h.annotations and h.annotations.read_only_hint for h in herramientas)


# endregion

# region Estaciones y filtros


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


async def test_puerta_de_atocha_sale_antes_que_atocha_cercanias(api: respx.MockRouter):
    """Given: las dos de Atocha. When: se busca «atocha». Then: la de los AVE va delante."""
    cercanias = PARADAS[1] | {"parada_id": "18000", "nombre": "Madrid-Atocha Cercanías"}
    api.get("/paradas").respond(json=[cercanias, *PARADAS])

    datos = await _llamar("buscar_estaciones", texto="atocha")

    assert [estacion["nombre"] for estacion in datos["result"]] == [
        "Madrid-Puerta de Atocha",
        "Madrid-Atocha Cercanías",
    ]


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


async def test_estadisticas_solo_cuentan_los_medidos(api: respx.MockRouter):
    """Given: trenes sin datos, cancelados y sin llegar. When: se resume. Then: no cuentan."""
    _con_trenes(
        api,
        _tren("000001", "2026-12-21T05:00", 240),
        _tren("000002", "2026-12-21T06:00", 300),
        _tren("000003", "2026-12-22T06:00", 1800, route_id="R2"),
        _tren("000004", "2026-12-22T06:00", None),
        _tren("000005", "2026-12-22T07:00", None, cancelado=True),
        _tren("000006", "2026-12-22T09:00", 600),
    )

    datos = await _llamar(
        "estadisticas_puntualidad", desde="2026-12-21", origen="Atocha", agrupar_por="tipo"
    )

    assert datos["trenes_medidos"] == 3
    assert datos["con_retraso"] == 2
    assert datos["pct_con_retraso"] == 66.7
    assert datos["retraso_medio_min"] == 13.0
    assert datos["retraso_mediano_min"] == 5.0
    assert datos["cancelados"] == 1
    assert datos["sin_datos"] == 1
    assert [(g["grupo"], g["trenes_medidos"]) for g in datos["grupos"]] == [
        ("AVE", 2),
        ("REGIONAL", 1),
    ]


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


async def test_avisa_si_hoy_han_salido_trenes_sin_datos(api: respx.MockRouter):
    """Given: ya han salido trenes. When: ninguno trae retraso. Then: hoy figura sin datos."""
    api.get("/rpc/cobertura").respond(json=[{"fecha": "2026-12-22", "trenes": 100, "con_datos": 0}])

    datos = await _llamar("estadisticas_puntualidad", desde="2026-12-22")

    assert datos["dias_sin_datos"] == ["2026-12-22"]
    assert datos["sin_datos"] == 100


# endregion

# region Un tren y los que circulan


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


async def test_consultar_un_tren_que_no_consta(api: respx.MockRouter):
    """Given: un número sin trenes. When: se consulta. Then: no afirma que no exista."""
    assert "Puede que ese día no circule" in await _error("consultar_tren", numero="99999")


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

# region Gráficos


async def test_los_graficos_llevan_su_pagina(api: respx.MockRouter):
    """Given: un cliente con MCP Apps. When: lista. Then: los gráficos dicen su página."""
    async with Client(servidor.mcp) as cliente:
        herramientas = (await cliente.list_tools()).tools
        [pagina] = (await cliente.read_resource(servidor.VISTA)).contents

    con_vista = {h.name for h in herramientas if h.meta == servidor.CON_VISTA}
    assert con_vista == {"grafico_puntualidad", "grafico_tren"}
    assert pagina.mime_type == "text/html;profile=mcp-app"


def test_los_graficos_llevan_los_colores_de_la_web():
    """Given: los colores de la web. When: cambian. Then: hay que cambiarlos en los gráficos."""
    web = FRONTEND / "src"
    estilos = (web / "index.css").read_text()

    for tema in (":root", ".dark"):
        [de_la_web, del_grafico] = [
            dict(re.findall(r"(--[\w-]+): (.+);", texto.split(f"{tema} {{")[1].split("}")[0]))
            for texto in (estilos, servidor.PAGINA)
        ]
        assert del_grafico and del_grafico.items() <= de_la_web.items()
    por_tipo = r'"?([A-Z. ]+)"?: "(hsl\(.+?\))"'
    tipos = re.findall(por_tipo, (web / "lib/colores.ts").read_text())
    assert tipos and re.findall(por_tipo, servidor.PAGINA) == tipos


async def test_el_grafico_por_dias_deja_ver_los_huecos(api: respx.MockRouter):
    """Given: un día sin datos. When: se dibuja. Then: sale vacío, no a cero, y se explica."""
    _con_trenes(
        api,
        _tren("000001", "2026-12-20T05:00", 600),
        _tren("000002", "2026-12-20T06:00", 0),
        _tren("000003", "2026-12-21T06:00", None),
        _tren("000004", "2026-12-22T06:00", 0),
    )

    datos = await _llamar("grafico_puntualidad", desde="2026-12-20", origen="Atocha", tipo="ave")

    assert datos["forma"] == "linea"
    assert [(p["etiqueta"], p["valor"]) for p in datos["puntos"]] == [
        ("20/12", 50.0),
        ("21/12", None),
        ("22/12", 0.0),
    ]
    assert datos["puntos"][0]["detalle"] == "1 de 2 con retraso"
    assert "Desde Madrid-Puerta de Atocha" in datos["subtitulo"]
    assert "huecos" in datos["nota"]
    # Con las fechas ya resueltas, para que mañana enseñe lo mismo.
    assert datos["enlace"] == (
        "http://localhost:8080/grafico?grafico=puntualidad&desde=2026-12-20&hasta=2026-12-22"
        "&origen=Atocha&tipo=ave&eje=dia&medida=pct_con_retraso"
    )


async def test_el_grafico_compara_solo_los_que_mas_trenes_tienen(
    api: respx.MockRouter, monkeypatch: pytest.MonkeyPatch
):
    """Given: más tipos de los que caben. When: se comparan. Then: van por valor y lo avisa."""
    monkeypatch.setattr(servidor, "MAX_BARRAS", 2)
    _con_trenes(
        api,
        _tren("000001", "2026-12-21T05:00", 60),
        _tren("000002", "2026-12-21T06:00", 60),
        _tren("000003", "2026-12-21T07:00", 60),
        _tren("000004", "2026-12-21T05:00", 600, route_id="R2"),
        _tren("000005", "2026-12-21T06:00", 600, route_id="R2"),
        _tren("000006", "2026-12-21T07:00", 6000, route_id=None),
    )

    datos = await _llamar("grafico_puntualidad", eje="tipo", medida="retraso_medio_min")

    assert (datos["forma"], datos["unidad"]) == ("barras", "min")
    assert [(p["etiqueta"], p["valor"]) for p in datos["puntos"]] == [
        ("REGIONAL", 10.0),
        ("AVE", 1.0),
    ]
    assert datos["nota"] == "Solo los 2 con más trenes; hay 1 más."


def _con_paradas(api: respx.MockRouter, codigo: str, *retrasos: int | None) -> None:
    """Horario del tren, una parada por retraso, con salida a las 9 de Madrid."""
    horarios = [
        {
            "parada_id": parada["parada_id"],
            "delay_segundos": retraso,
            "llegada": f"2026-12-22T{8 + n:02}:00:00+00:00",
            "salida": f"2026-12-22T{8 + n:02}:05:00+00:00",
        }
        for n, (parada, retraso) in enumerate(zip(PARADAS, retrasos, strict=False))
    ]
    detalle = {"route_id": "R1", "proxima_parada": None, "horarios": horarios, "posiciones": []}
    api.get("/circulaciones", params={"codigo_tren": f"eq.{codigo}"}).respond(json=[detalle])
    api.get("/circulaciones", params={"principal": f"eq.{codigo}"}).respond(json=[])


async def test_grafico_de_un_tren_elige_la_variante_con_mas_datos(api: respx.MockRouter):
    """Given: un número con dos variantes. When: se dibuja. Then: la que tiene más medidas."""
    _con_trenes(api, _tren("031621", "2026-12-22T08:00", 0), _tren("031622", "2026-12-22T08:00", 0))
    _con_paradas(api, "031621", None, 60)
    _con_paradas(api, "031622", 300, None, -120)

    datos = await _llamar("grafico_tren", numero="AVE 3162")

    assert [(p["detalle"], p["valor"]) for p in datos["puntos"]] == [
        ("09:05", 5.0),
        ("10:00", None),
        ("11:00", -2.0),
    ]
    assert datos["enlace"].endswith("/grafico?grafico=tren&numero=03162&fecha=2026-12-22")


@pytest.mark.parametrize(
    ("herramienta", "argumentos"),
    [("grafico_puntualidad", {}), ("grafico_tren", {"numero": "03162"})],
)
async def test_sin_datos_no_hay_grafico_vacio(
    api: respx.MockRouter, herramienta: str, argumentos: dict[str, str]
):
    """Given: un tren del que no se sabe nada. When: se dibuja. Then: lo dice, y no con un 0."""
    _con_trenes(api, _tren("031621", "2026-12-22T08:00", None))
    _con_paradas(api, "031621", None, None)

    assert "No significa que" in await _error(herramienta, **argumentos)


async def test_la_pagina_de_los_graficos_trae_su_politica_de_seguridad():
    """Given: la página de los gráficos. When: se abre. Then: solo ejecuta su propio código."""
    pagina = await _abrir("/grafico")

    politica = pagina.headers["content-security-policy"]
    assert pagina.text == servidor.PAGINA
    assert "script-src 'sha256-" in politica and "script-src 'unsafe" not in politica


# endregion

# region Sin MCP


async def test_una_direccion_contesta_lo_mismo_que_la_herramienta(api: respx.MockRouter):
    """Given: un asistente sin MCP. When: abre una dirección. Then: lee lo mismo que con MCP."""
    busqueda = _con_trenes(api, _tren("031621", "2026-12-22T08:00", 600))

    por_mcp = await _llamar("buscar_trenes", origen="Atocha", limite=1)
    por_direccion = await _abrir(
        "/consulta/buscar_trenes?origen=Atocha&limite=1", **{"X-Forwarded-For": "203.0.113.7"}
    )

    assert por_direccion.json() == por_mcp
    assert busqueda.calls.last.request.headers["x-real-ip"] == "203.0.113.7"


async def test_el_enlace_del_grafico_es_de_la_web_por_la_que_se_entra(api: respx.MockRouter):
    """Given: una web con HTTPS. When: se pide un gráfico. Then: el enlace es de esa web."""
    _con_trenes(api, _tren("031621", "2026-12-22T05:00", 600))

    respuesta = await _abrir(
        "/consulta/grafico_puntualidad", **{"Host": "localhost:443", "X-Forwarded-Proto": "https"}
    )

    assert respuesta.json()["enlace"].startswith("https://localhost:443/grafico?")


@pytest.mark.parametrize(
    ("direccion", "pista"),
    [
        ("nada", "Las consultas son: buscar_estaciones, buscar_trenes"),
        ("buscar_trenes?origin=Atocha", "no tiene origin. Sus argumentos son: origen, destino"),
        ("buscar_trenes?origen=Madrid", "Madrid-Chamartín; Madrid-Puerta de Atocha"),
        ("buscar_trenes?limite=1000", "less than or equal to 100"),
    ],
)
async def test_una_direccion_mala_explica_como_corregirla(
    api: respx.MockRouter, direccion: str, pista: str
):
    """Given: una dirección con un error. When: se abre. Then: dice qué hay que cambiar."""
    respuesta = await _abrir(f"/consulta/{direccion}")

    assert respuesta.status_code == 200
    assert pista in respuesta.json()["error"]


async def test_la_ayuda_trae_todas_las_consultas():
    """Given: quien no sabe qué preguntar. When: abre la ayuda. Then: están todas, explicadas."""
    ayuda = (await _abrir("/consulta/")).json()

    async with Client(servidor.mcp) as cliente:
        herramientas = (await cliente.list_tools()).tools
    assert ayuda["consultas"].keys() == {h.name for h in herramientas}
    assert "Estación de subida" in str(ayuda["consultas"]["buscar_trenes"]["argumentos"]["origen"])
    assert (await _abrir("/consulta")).json() == ayuda


async def test_los_ejemplos_de_la_guia_para_asistentes_contestan(api: respx.MockRouter):
    """Given: las direcciones de llms.txt. When: se abren. Then: ninguna da error."""
    _con_trenes(api, _tren("031621", "2026-12-22T08:00", 600))
    _con_paradas(api, "031621", 0, 600)
    api.get("/posiciones").respond(json=[])
    guia = (FRONTEND / "public/llms.txt").read_text(encoding="utf-8")

    ejemplos = re.findall(r"\((/consulta/[^)]+)\)", guia)
    respuestas = {ejemplo: (await _abrir(ejemplo)).json() for ejemplo in ejemplos}

    assert len(respuestas) > 5
    assert {e: r["error"] for e, r in respuestas.items() if "error" in r} == {}


# endregion

# region API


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
