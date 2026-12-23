"""Tests del stack de Docker Compose ya levantado: qué se expone y si una copia se recupera.

Escriben y restauran la base, así que solo sirven contra un stack desechable. Se omiten sin
`TEST_STACK_ENV`, la ruta del `.env` con el que se levantó (ver docs/steering/testing.md).
"""

import json
import os
import subprocess
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from dotenv import dotenv_values
from mcp import Client

RAIZ = Path(__file__).parent.parent.parent
ENV = os.environ.get("TEST_STACK_ENV", "")

pytestmark = pytest.mark.skipif(not ENV, reason="Falta TEST_STACK_ENV")

RUTA = {
    "route_id": "prueba",
    "tipo_servicio": "AVE",
    "origen_nombre": "Origen",
    "destino_nombre": "Destino",
}
CIRCULACION = {
    "codigo_tren": "000011",
    "fecha": "2026-02-20",
    "trip_id": "0000112026-02-20",
    "route_id": "prueba",
    "hora_salida": "10:00",
    "hora_llegada": "12:00",
}


def _ejecutar(*orden: str) -> str:
    """Ejecuta una orden en la raíz del repo y devuelve su salida; falla si la orden falla."""
    entorno = os.environ | {"COMPOSE_ENV_FILES": ENV}
    return subprocess.run(
        orden, cwd=RAIZ, env=entorno, check=True, text=True, stdout=subprocess.PIPE
    ).stdout


@pytest.fixture(scope="module")
def publica() -> Iterator[httpx.Client]:
    """La puerta que Caddy abre a internet."""
    with httpx.Client(base_url=f"http://127.0.0.1:{dotenv_values(ENV)['FRONTEND_PORT']}") as c:
        yield c


@pytest.fixture(scope="module")
def interna() -> Iterator[httpx.Client]:
    """La API que usa la ingesta, con su clave. Exige que la base esté vacía."""
    valores = dotenv_values(ENV)
    with httpx.Client(
        base_url=f"http://127.0.0.1:{valores['API_PORT']}/rest/v1",
        headers={"Authorization": f"Bearer {valores['SERVICE_ROLE_KEY']}"},
    ) as c:
        if c.get("/circulaciones", params={"limit": 1}).raise_for_status().json():
            pytest.exit("El stack de TEST_STACK_ENV tiene datos: estos tests los borrarían")
        c.post("/rutas", json=RUTA).raise_for_status()
        c.post("/circulaciones", json=CIRCULACION).raise_for_status()
        yield c


@pytest.fixture
def copia_de_hoy() -> Iterator[Path]:
    """La copia que hará el test. Se borra al acabar: el stack real usa la misma carpeta."""
    carpeta = RAIZ / "copias"
    previas = set(carpeta.iterdir())
    copia = carpeta / f"open-tren-{datetime.now(UTC):%Y-%m-%d}.dump"
    assert copia not in previas, "Ya hay una copia de hoy y el test restauraría esa"
    yield copia
    nuevas = [f"/copias/{fichero.name}" for fichero in set(carpeta.iterdir()) - previas]
    _ejecutar("docker", "compose", "exec", "-T", "copias", "rm", *nuevas)


def test_solo_caddy_publica_puertos_fuera_del_equipo():
    """Given: el perfil de producción. When: se mira qué publica. Then: solo Caddy se abre."""
    config = json.loads(
        _ejecutar("docker", "compose", "--profile", "produccion", "config", "--format", "json")
    )

    abiertos = {
        (nombre, puerto["published"])
        for nombre, servicio in config["services"].items()
        for puerto in servicio.get("ports", [])
        if puerto.get("host_ip") != "127.0.0.1"
    }

    assert abiertos == {("caddy", "80"), ("caddy", "443")}


def test_la_web_lleva_cabeceras_de_seguridad(publica: httpx.Client):
    """Given: la web. When: se pide cada tipo de fichero. Then: todos llevan la política."""
    for ruta in ("/", "/env.js", "/trazados.json", "/rest/v1/rutas"):
        respuesta = publica.get(ruta).raise_for_status()
        assert "default-src 'self'" in respuesta.headers["Content-Security-Policy"], ruta
        assert respuesta.headers["X-Content-Type-Options"] == "nosniff", ruta


def test_desde_fuera_solo_se_lee_aunque_se_tenga_la_clave(
    publica: httpx.Client, interna: httpx.Client
):
    """Given: la clave de la ingesta. When: se usa en la API pública. Then: no sirve de nada."""
    clave = {"Authorization": interna.headers["Authorization"]}

    escrituras = [
        publica.request(metodo, "/rest/v1/rutas?route_id=eq.prueba", headers=clave, json={})
        for metodo in ("POST", "PATCH", "PUT", "DELETE")
    ]
    funcion = publica.get(
        "/rest/v1/rpc/servicio_cancelado",
        headers=clave,
        params={"p_codigo_tren": "000011", "p_ahora": "2026-02-20T10:00:00Z"},
    )

    assert {r.status_code for r in escrituras} == {403}
    assert funcion.status_code == 401
    assert publica.get("/rest/v1/rutas?route_id=eq.prueba").json()[0]["route_id"] == "prueba"


@pytest.mark.asyncio
async def test_un_agente_consulta_por_la_puerta_publica(
    publica: httpx.Client, interna: httpx.Client
):
    """Given: un tren sin datos. When: un agente pide cifras en /mcp. Then: llegan de la base."""
    async with Client(f"{publica.base_url}/mcp") as agente:
        resultado = await agente.call_tool(
            "estadisticas_puntualidad", {"desde": "2026-02-20", "hasta": "2026-02-20"}
        )

    assert resultado.structured_content is not None, resultado.content
    assert resultado.structured_content["sin_datos"] == 1
    # Sin sesiones no hay nada que escuchar: un GET no puede dejar conexiones abiertas.
    assert publica.get("/mcp").status_code == 405


def test_un_grafico_enlaza_a_la_web_por_la_que_se_pide(
    publica: httpx.Client, interna: httpx.Client
):
    """Given: un tren con retraso, tras Caddy. When: se dibuja. Then: el enlace abre la página."""
    paradas = [{"parada_id": p, "nombre": p, "latitud": 40, "longitud": -3} for p in ("A", "B")]
    interna.post("/paradas", json=paradas).raise_for_status()
    horarios = [
        {
            "codigo_tren": "000011",
            "fecha": "2026-02-20",
            "orden": orden,
            "parada_id": parada["parada_id"],
            "llegada": f"2026-02-20T1{orden}:00:00Z",
            "salida": f"2026-02-20T1{orden}:00:00Z",
        }
        for orden, parada in enumerate(paradas)
    ]
    interna.post("/horarios", json=horarios).raise_for_status()
    interna.patch(
        "/circulaciones",
        params={"codigo_tren": "eq.000011"},
        json={"con_datos": True, "delay_segundos": 300},
    ).raise_for_status()
    argumentos = {"desde": "2026-02-19", "hasta": "2026-02-20"}

    respuesta = publica.post(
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
    pagina = publica.get(enlace.raw_path.decode()).raise_for_status()

    assert (enlace.scheme, enlace.host) == ("https", "tren.example")
    # Con la política de la web además de la suya, el navegador no ejecutaría la página.
    [politica] = pagina.headers.get_list("Content-Security-Policy")
    assert "script-src 'sha256-" in politica


def test_la_busqueda_limita_las_peticiones_seguidas(publica: httpx.Client):
    """Given: un visitante. When: busca 30 veces seguidas. Then: unas pasan y otras no."""
    dias = {"p_desde": "2026-02-20", "p_hasta": "2026-02-20"}

    codigos = [
        publica.get("/rest/v1/rpc/buscar_trenes", params=dias).status_code for _ in range(30)
    ]

    assert codigos[0] == 200
    assert set(codigos) == {200, 429}


def test_cada_visitante_tiene_su_limite(publica: httpx.Client):
    """Given: un visitante que ha gastado su límite. When: busca otro. Then: el otro sí pasa."""
    dias = {"p_desde": "2026-02-21", "p_hasta": "2026-02-21"}

    def buscar(ip: str) -> int:
        cabeceras = {"X-Real-IP": ip}
        return publica.get("/rest/v1/rpc/buscar_trenes", params=dias, headers=cabeceras).status_code

    assert 429 in [buscar("203.0.113.1") for _ in range(30)]
    assert buscar("203.0.113.2") == 200


def test_una_copia_se_puede_restaurar(interna: httpx.Client, copia_de_hoy: Path):
    """Given: una copia. When: se pierden los datos y se restaura. Then: vuelven y se escribe."""
    _ejecutar("docker", "compose", "exec", "-T", "copias", "copiar")
    interna.delete("/circulaciones", params={"codigo_tren": "eq.000011"}).raise_for_status()
    # Como si una migración posterior a la copia hubiese añadido una tabla.
    posterior = "create table public.posterior (); create view public.vista as table public.rutas"
    _ejecutar("docker", "compose", "exec", "-T", "db", "psql", "-U", "postgres", "-c", posterior)
    assert interna.get("/circulaciones").json() == []

    _ejecutar("make", "restaurar", f"COPIA=copias/{copia_de_hoy.name}")

    assert interna.get("/circulaciones").raise_for_status().json()[0]["codigo_tren"] == "000011"
    interna.post("/rutas", json={"route_id": "posterior"}).raise_for_status()
