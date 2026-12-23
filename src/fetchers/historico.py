"""Fetcher del histórico: lo lee de la API pública y de las releases de GitHub donde se guarda."""

from datetime import UTC, date, datetime
from typing import Any, override

from .base import BaseFetcher, FetcherError, FetcherResult

#: Un día publicado: `2026-12-23.tar.xz`.
EXTENSION = ".tar.xz"

#: Filas que da PostgREST como mucho en cada respuesta (`PGRST_DB_MAX_ROWS`).
FILAS_POR_PAGINA = 1000


class HistoricoFetcher(BaseFetcher[list[Any]]):
    """Lista y descarga los días publicados, y lee tablas enteras de la API pública."""

    def __init__(self, user_agent: str, repo: str, token: str = "") -> None:
        """Inicializa el fetcher.

        Args:
            user_agent: User-Agent header.
            repo: Repositorio de GitHub, `propietario/nombre`.
            token: Credencial de GitHub. No hace falta, pero sin ella hay menos consultas por hora.
        """
        super().__init__(user_agent)
        self.repo = repo
        self.token = token

    @override
    async def fetch(self) -> FetcherResult[list[Any]]:
        """Obtiene las releases del repositorio, con sus archivos.

        Raises:
            FetcherError: Si hay un error HTTP.
        """
        # shortcut: 100 releases, una por mes; en 2035 habrá que pedir la segunda página.
        url = f"https://api.github.com/repos/{self.repo}/releases?per_page=100"
        cabeceras = {"Authorization": f"Bearer {self.token}"} if self.token else None
        response = await self._http_get(url, cabeceras=cabeceras)
        return FetcherResult(data=response.json(), timestamp=datetime.now(UTC), url=url)

    async def publicados(self) -> dict[date, str]:
        """Dirección de descarga de cada día publicado.

        Raises:
            FetcherError: Si hay un error HTTP.
        """
        return {
            date.fromisoformat(archivo["name"].removesuffix(EXTENSION)): archivo[
                "browser_download_url"
            ]
            for release in (await self.fetch()).data
            if release["tag_name"].startswith("datos-")
            for archivo in release["assets"]
            # Una subida cortada deja un archivo inservible en otro estado.
            if archivo["name"].endswith(EXTENSION) and archivo["state"] == "uploaded"
        }

    async def descargar(self, url: str) -> bytes:
        """Descarga un día publicado.

        Raises:
            FetcherError: Si hay un error HTTP.
        """
        return (await self._http_get(url, redirigir=True)).content

    async def leer_csv(self, consulta: str) -> bytes:
        """Lee entera una consulta a la API pública, página a página.

        Args:
            consulta: Dirección completa con al menos un parámetro. Debe llevar un orden único: si no,
                las páginas podrían repetir filas y saltarse otras.

        Returns:
            Las filas en CSV, con los nombres de las columnas en la primera línea; vacío si no hay.

        Raises:
            FetcherError: Si hay un error HTTP o las filas cambian mientras se leen.
        """
        lineas: list[bytes] = []
        leidas, total = 0, None
        while total is None or leidas < total:
            # shortcut: sin índice por fecha, cada página recorre la tabla: 0,4 s con un año de datos.
            # Si la base corta la consulta, basta `create index … using brin (fecha)`.
            response = await self._http_get(
                f"{consulta}&limit={FILAS_POR_PAGINA}&offset={leidas}",
                cabeceras={"Accept": "text/csv", "Prefer": "count=exact"},
            )
            # `0-999/1545`, o `*/0` si no hay filas.
            rango, _, cuantas = response.headers["Content-Range"].partition("/")
            if total is not None and int(cuantas) != total:
                raise FetcherError("Los datos han cambiado mientras se leían", url=consulta)
            total = int(cuantas)
            if total == 0:
                return b""
            leidas = int(rango.partition("-")[2]) + 1
            columnas, _, filas = response.content.partition(b"\n")
            lineas += [filas] if lineas else [columnas, filas]
        return b"\n".join(lineas) + b"\n"
