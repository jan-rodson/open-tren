"""Descargas por HTTP."""

from collections.abc import Mapping

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from src.config import USER_AGENT


def _es_pasajero(error: BaseException) -> bool:
    """Si a la siguiente puede ir bien: un corte de red o un fallo del servidor."""
    if isinstance(error, httpx.HTTPStatusError):
        return error.response.is_server_error
    return isinstance(error, httpx.TransportError)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(max=10),
    retry=retry_if_exception(_es_pasajero),
    reraise=True,
)
def descargar(
    url: str, *, cabeceras: Mapping[str, str] | None = None, segundos: float = 30
) -> httpx.Response:
    """Descarga una dirección, con dos reintentos si el fallo parece pasajero.

    Args:
        url: Dirección completa.
        cabeceras: Cabeceras que se añaden a la petición.
        segundos: Lo que se espera sin recibir nada antes de darla por perdida.

    Raises:
        httpx.HTTPError: Si no llega una respuesta correcta.
    """
    return httpx.get(
        url,
        headers={"User-Agent": USER_AGENT, **(cabeceras or {})},
        follow_redirects=True,
        timeout=segundos,
    ).raise_for_status()
