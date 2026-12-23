"""Tests del fetcher del histórico con la API pública y GitHub simulados."""

from datetime import date

import httpx
import pytest
import respx

from src.fetchers import FetcherError, HistoricoFetcher

TABLA = "https://web.example/rest/v1/rutas"
CONSULTA = f"{TABLA}?order=route_id"


def _pagina(rango: str, cuerpo: str) -> httpx.Response:
    return httpx.Response(206, headers={"Content-Range": rango}, text=cuerpo)


@pytest.fixture
def fetcher(test_user_agent: str) -> HistoricoFetcher:
    return HistoricoFetcher(test_user_agent, "propietario/repo")


@respx.mock
@pytest.mark.asyncio
async def test_leer_csv_junta_las_paginas(fetcher: HistoricoFetcher):
    """Given: más filas de las que caben en una respuesta. When: se lee. Then: están todas."""
    ruta = respx.get(TABLA).mock(
        side_effect=[
            _pagina("0-1/3", 'route_id,nombre\nA,"Uno, dos"\nB,'),
            _pagina("2-2/3", "route_id,nombre\nC,Tres"),
        ]
    )

    async with fetcher:
        assert await fetcher.leer_csv(CONSULTA) == b'route_id,nombre\nA,"Uno, dos"\nB,\nC,Tres\n'

    assert [llamada.request.url.params["offset"] for llamada in ruta.calls] == ["0", "2"]


@respx.mock
@pytest.mark.asyncio
async def test_leer_csv_sin_filas_esta_vacio(fetcher: HistoricoFetcher):
    """Given: una consulta sin filas. When: se lee. Then: no hay ni cabecera."""
    respx.get(TABLA).mock(return_value=_pagina("*/0", "route_id,nombre\n"))

    async with fetcher:
        assert await fetcher.leer_csv(CONSULTA) == b""


@respx.mock
@pytest.mark.asyncio
async def test_leer_csv_si_cambian_las_filas_falla(fetcher: HistoricoFetcher):
    """Given: una tabla que crece entre dos páginas. When: se lee. Then: no se da por buena."""
    respx.get(TABLA).mock(
        side_effect=[_pagina("0-0/2", "route_id\nA"), _pagina("1-1/3", "route_id\nA")]
    )

    async with fetcher:
        with pytest.raises(FetcherError, match="han cambiado"):
            await fetcher.leer_csv(CONSULTA)


@respx.mock
@pytest.mark.asyncio
async def test_publicados_solo_cuenta_los_dias_subidos_enteros(fetcher: HistoricoFetcher):
    """Given: una subida cortada y otra release. When: se listan los días. Then: no cuentan."""

    def archivo(nombre: str, estado: str = "uploaded") -> dict[str, str]:
        url = f"https://github.example/{nombre}"
        return {"name": nombre, "state": estado, "browser_download_url": url}

    respx.get("https://api.github.com/repos/propietario/repo/releases").respond(
        json=[
            {
                "tag_name": "datos-2026-12",
                "assets": [
                    archivo("2026-12-22.tar.xz"),
                    archivo("2026-12-23.tar.xz", "starter"),
                ],
            },
            {"tag_name": "v1.0", "assets": [archivo("open-tren.tar.xz")]},
        ]
    )

    async with fetcher:
        publicados = await fetcher.publicados()

    assert publicados == {date(2026, 12, 22): "https://github.example/2026-12-22.tar.xz"}


@respx.mock
@pytest.mark.asyncio
async def test_descargar_sigue_la_redireccion_de_github(fetcher: HistoricoFetcher):
    """Given: un archivo que GitHub sirve desde otra dirección. When: se baja. Then: llega."""
    url = "https://github.example/2026-12-22.tar.xz"
    respx.get(url).respond(302, headers={"Location": "https://almacen.example/dia"})
    respx.get("https://almacen.example/dia").respond(content=b"dia")

    async with fetcher:
        assert await fetcher.descargar(url) == b"dia"
