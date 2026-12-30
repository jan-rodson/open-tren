"""Tests del stack de Docker Compose ya levantado: qué se expone y si una copia se recupera.

Escriben y restauran la base, así que solo sirven contra un stack desechable. Se omiten sin la
variable `TEST_STACK` (ver CONTRIBUTING.md).
"""

import json
import os
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from mcp import Client

RAIZ = Path(__file__).parent.parent.parent

pytestmark = pytest.mark.skipif("TEST_STACK" not in os.environ, reason="Falta TEST_STACK")


def _ejecutar(*orden: str) -> str:
    """Ejecuta una orden en la raíz del repo y devuelve su salida; falla si la orden falla."""
    return subprocess.run(orden, cwd=RAIZ, check=True, text=True, stdout=subprocess.PIPE).stdout


def _compose(*orden: str) -> str:
    return _ejecutar("docker", "compose", *orden)


def _sql(sentencias: str) -> str:
    """Las ejecuta con el usuario de la ingesta y devuelve lo que responden."""
    psql = ["psql", "-U", "postgres", "-v", "ON_ERROR_STOP=1", "-qAtc", sentencias]
    return _compose("exec", "-T", "db", *psql).strip()


@pytest.fixture(scope="module")
def web() -> Iterator[httpx.Client]:
    """La puerta que Caddy abre a internet."""
    with httpx.Client(base_url=f"http://{_compose('port', 'front', '80').strip()}") as cliente:
        yield cliente


@pytest.fixture(scope="module")
def tren() -> None:
    """Un tren del que Renfe no ha informado. Exige que la base esté vacía."""
    if _sql("select count(*) from circulaciones") != "0":
        pytest.exit("El stack tiene datos: estos tests los borrarían")
    _sql("""
        insert into rutas (route_id, tipo_servicio, origen_nombre, destino_nombre)
        values ('prueba', 'AVE', 'Origen', 'Destino');
        insert into circulaciones (codigo_tren, fecha, trip_id, route_id, hora_salida, hora_llegada)
        values ('000011', '2026-02-20', '0000112026-02-20', 'prueba', '10:00', '12:00')
    """)


@pytest.fixture
def copia_de_hoy() -> Iterator[Path]:
    """La copia que hará el test. Se borra al acabar: el stack real usa la misma carpeta."""
    carpeta = RAIZ / "copias"
    previas = set(carpeta.iterdir())
    copia = carpeta / f"open-tren-{datetime.now(UTC):%Y-%m-%d}.dump"
    assert copia not in previas, "Ya hay una copia de hoy y el test restauraría esa"
    yield copia
    nuevas = [f"/copias/{fichero.name}" for fichero in set(carpeta.iterdir()) - previas]
    _compose("exec", "-T", "copias", "rm", *nuevas)


def test_solo_caddy_publica_puertos_fuera_del_equipo():
    """Given: el perfil de producción. When: se mira qué publica. Then: solo Caddy se abre."""
    config = json.loads(_compose("--profile", "produccion", "config", "--format", "json"))

    abiertos = {
        (nombre, puerto["published"])
        for nombre, servicio in config["services"].items()
        for puerto in servicio.get("ports", [])
        if puerto.get("host_ip") != "127.0.0.1"
    }

    assert abiertos == {("caddy", "80"), ("caddy", "443")}


def test_la_web_lleva_cabeceras_de_seguridad(web: httpx.Client):
    """Given: la web. When: se pide cada tipo de fichero. Then: todos llevan la política."""
    for ruta in ("/", "/trazados.json", "/rest/v1/rutas"):
        respuesta = web.get(ruta).raise_for_status()
        assert "default-src 'self'" in respuesta.headers["Content-Security-Policy"], ruta
        assert respuesta.headers["X-Content-Type-Options"] == "nosniff", ruta


def test_lo_que_guarda_railway_solo_depende_de_la_direccion(web: httpx.Client):
    """Given: una caché que no mira nada más. When: alguien pide CSV. Then: no llega a otro."""
    csv = {"Accept": "text/csv"}
    dias = {"p_desde": "2026-02-19", "p_hasta": "2026-02-19"}

    tabla = web.get("/rest/v1/rutas", headers=csv).raise_for_status()
    busqueda = web.get("/rest/v1/rpc/buscar_trenes", params=dias, headers=csv).raise_for_status()

    assert tabla.headers["Cache-Control"] == "no-store"
    assert web.get("/consulta/").headers["Cache-Control"] == "no-store"
    assert "max-age" in busqueda.headers["Cache-Control"]
    # Con cualquiera de las dos, Railway puede no guardarla.
    assert "Content-Range" not in busqueda.headers
    assert "Vary" not in busqueda.headers
    assert busqueda.json() == {"trenes": [], "tramos": []}


def test_una_direccion_que_no_existe_da_404(web: httpx.Client):
    """Given: una dirección inventada. When: se pide. Then: es un error, con enlace a la web."""
    respuesta = web.get("/no-existe")

    assert respuesta.status_code == 404
    assert 'href="/"' in respuesta.text


def test_desde_fuera_solo_se_lee(web: httpx.Client, tren: None):
    """Given: la API pública. When: se escribe o se llama a algo interno. Then: no deja."""
    ruta = "/rest/v1/rutas?route_id=eq.prueba"
    cancelado = {"p_codigo_tren": "000011", "p_ahora": "2026-02-20T10:00:00Z"}

    escrituras = {
        web.request(metodo, ruta, json={}).status_code
        for metodo in ("POST", "PATCH", "PUT", "DELETE")
    }
    interna = web.get("/rest/v1/rpc/servicio_cancelado", params=cancelado)
    lectura = web.get(ruta, headers={"Authorization": "Bearer cualquiera"})

    assert escrituras == {403}
    assert interna.status_code == 401
    assert lectura.json()[0]["route_id"] == "prueba"


async def test_un_agente_consulta_por_la_puerta_publica(web: httpx.Client, tren: None):
    """Given: un tren sin datos. When: un agente pide cifras en /mcp. Then: llegan de la base."""
    async with Client(f"{web.base_url}/mcp") as agente:
        resultado = await agente.call_tool(
            "estadisticas_puntualidad", {"desde": "2026-02-20", "hasta": "2026-02-20"}
        )

    assert resultado.structured_content is not None, resultado.content
    assert resultado.structured_content["sin_datos"] == 1
    # Sin sesiones no hay nada que escuchar: un GET no puede dejar conexiones abiertas.
    assert web.get("/mcp").status_code == 405


def test_sin_mcp_basta_con_abrir_direcciones(web: httpx.Client, tren: None):
    """Given: un asistente que solo abre páginas. When: sigue los enlaces. Then: todas se leen."""
    tipos = {
        "/": "text/html; charset=utf-8",
        "/metodologia": "text/html; charset=utf-8",
        "/metodologia.md": "text/markdown; charset=utf-8",
        "/llms.txt": "text/plain; charset=utf-8",
        "/consulta/": "application/json",
    }

    paginas = {ruta: web.get(ruta).raise_for_status() for ruta in tipos}
    cifras = web.get("/consulta/estadisticas_puntualidad?desde=2026-02-20&hasta=2026-02-20").json()
    api = web.get("/rest/v1/").json()

    assert {ruta: pagina.headers["Content-Type"] for ruta, pagina in paginas.items()} == tipos
    # Sin JavaScript: la portada enlaza a la guía y la metodología ya trae su texto.
    assert 'href="/llms.txt"' in paginas["/"].text
    assert "<h1>Metodología y fuentes</h1>" in paginas["/metodologia"].text
    assert cifras["sin_datos"] == 1
    # Quien va directo a las tablas encuentra ahí las reglas para no equivocarse.
    assert "con_datos=is.true" in api["info"]["description"]


def test_un_grafico_enlaza_a_la_web_por_la_que_se_pide(web: httpx.Client, tren: None):
    """Given: un tren con retraso, tras Caddy. When: se dibuja. Then: el enlace abre la página."""
    _sql("""
        insert into paradas (parada_id, nombre, latitud, longitud)
        values ('A', 'A', 40, -3), ('B', 'B', 40, -3);
        insert into horarios (codigo_tren, fecha, orden, parada_id, llegada, salida)
        values ('000011', '2026-02-20', 0, 'A', '2026-02-20 10:00Z', '2026-02-20 10:00Z'),
               ('000011', '2026-02-20', 1, 'B', '2026-02-20 11:00Z', '2026-02-20 11:00Z');
        update circulaciones set con_datos = true, delay_segundos = 300
    """)
    argumentos = {"desde": "2026-02-19", "hasta": "2026-02-20"}

    respuesta = web.post(
        "/mcp",
        headers={
            "Accept": "application/json, text/event-stream",
            "Host": "tren.example",
            "X-Forwarded-Proto": "https",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "grafico_puntualidad", "arguments": argumentos},
        },
    ).raise_for_status()
    resultado = respuesta.json()["result"]
    assert not resultado.get("isError"), resultado["content"]
    enlace = httpx.URL(resultado["structuredContent"]["enlace"])
    pagina = web.get(enlace.raw_path.decode()).raise_for_status()

    assert (enlace.scheme, enlace.host) == ("https", "tren.example")
    # Con la política de la web además de la suya, el navegador no ejecutaría la página.
    [politica] = pagina.headers.get_list("Content-Security-Policy")
    assert "script-src 'sha256-" in politica


def test_la_busqueda_limita_las_peticiones_seguidas(web: httpx.Client):
    """Given: un visitante. When: busca 30 veces seguidas. Then: unas pasan y otras no."""
    dias = {"p_desde": "2026-02-20", "p_hasta": "2026-02-20"}

    codigos = [web.get("/rest/v1/rpc/buscar_trenes", params=dias).status_code for _ in range(30)]

    assert codigos[0] == 200
    assert set(codigos) == {200, 429}


def test_cada_visitante_tiene_su_limite(web: httpx.Client):
    """Given: un visitante que ha gastado su límite. When: busca otro. Then: el otro sí pasa."""
    dias = {"p_desde": "2026-02-21", "p_hasta": "2026-02-21"}

    def buscar(ip: str) -> int:
        cabeceras = {"X-Real-IP": ip}
        return web.get("/rest/v1/rpc/buscar_trenes", params=dias, headers=cabeceras).status_code

    assert 429 in [buscar("203.0.113.1") for _ in range(30)]
    assert buscar("203.0.113.2") == 200


def test_una_copia_se_puede_restaurar(web: httpx.Client, tren: None, copia_de_hoy: Path):
    """Given: una copia. When: se pierden los datos y se restaura. Then: vuelven y se escribe."""
    _compose("exec", "-T", "copias", "copiar")
    # La tabla y la vista, como si una migración posterior a la copia las hubiese añadido.
    _sql("delete from circulaciones; create table posterior (); create view vista as table rutas")

    _ejecutar("make", "restaurar", f"COPIA=copias/{copia_de_hoy.name}")

    [recuperado] = web.get("/rest/v1/circulaciones").raise_for_status().json()
    assert recuperado["codigo_tren"] == "000011"
    _sql("insert into rutas (route_id) values ('posterior')")
