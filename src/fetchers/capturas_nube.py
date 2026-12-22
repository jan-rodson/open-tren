"""Fetcher de las capturas que guarda GitHub Actions en la rama `capturas`."""

from datetime import UTC, datetime
from typing import Any, override

from .base import BaseFetcher, FetcherResult

#: Rama en la que escribe `.github/workflows/captura.yml`.
RAMA = "capturas"


class CapturasNubeFetcher(BaseFetcher[dict[str, Any]]):
    """Lista y descarga capturas de un repositorio público, sin credenciales."""

    def __init__(self, user_agent: str, repo: str) -> None:
        """Inicializa el fetcher.

        Args:
            user_agent: User-Agent header.
            repo: Repositorio de GitHub, `propietario/nombre`.
        """
        super().__init__(user_agent)
        self.repo = repo

    @override
    async def fetch(self) -> FetcherResult[dict[str, Any]]:
        """Obtiene el árbol de archivos de la rama.

        Raises:
            FetcherError: Si hay un error HTTP o la rama no existe.
        """
        url = f"https://api.github.com/repos/{self.repo}/git/trees/{RAMA}?recursive=1"
        response = await self._http_get(url)
        return FetcherResult(data=response.json(), timestamp=datetime.now(UTC), url=url)

    async def descargar(self, ruta: str) -> bytes:
        """Descarga un archivo de la rama.

        Raises:
            FetcherError: Si hay un error HTTP.
        """
        url = f"https://raw.githubusercontent.com/{self.repo}/{RAMA}/{ruta}"
        return (await self._http_get(url)).content
