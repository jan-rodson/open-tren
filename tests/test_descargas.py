"""Tests de las descargas: cuándo se reintentan."""

import httpx
import pytest
import respx

from src.descargas import descargar

URL = "https://datos.example/feed.json"


@respx.mock
def test_un_fallo_pasajero_se_reintenta():
    """Given: un corte de red y un fallo del servidor. When: se descarga. Then: a la tercera va."""
    ruta = respx.get(URL).mock(
        side_effect=[httpx.ConnectError("sin red"), httpx.Response(503), httpx.Response(200)]
    )

    assert descargar(URL, cabeceras={"Accept": "text/csv"}).status_code == 200

    peticion = ruta.calls.last.request
    assert ruta.call_count == 3
    assert peticion.headers["Accept"] == "text/csv"
    assert "OpenTren" in peticion.headers["User-Agent"]


@pytest.mark.parametrize(("codigo", "intentos"), [(404, 1), (500, 3)])
@respx.mock
def test_un_error_que_sigue_se_propaga(codigo: int, intentos: int):
    """Given: siempre el mismo error. When: se descarga. Then: solo se insiste si puede cambiar."""
    ruta = respx.get(URL).respond(codigo)

    with pytest.raises(httpx.HTTPStatusError):
        descargar(URL)

    assert ruta.call_count == intentos


@respx.mock
def test_sigue_las_redirecciones():
    """Given: un archivo que GitHub sirve desde otra dirección. When: se descarga. Then: llega."""
    respx.get(URL).respond(302, headers={"Location": "https://almacen.example/feed.json"})
    respx.get("https://almacen.example/feed.json").respond(content=b"feed")

    assert descargar(URL).content == b"feed"
