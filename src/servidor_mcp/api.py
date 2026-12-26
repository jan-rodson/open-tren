"""Lectura de los datos por la API pública: lo que no puede leer la web, el servidor MCP tampoco."""

import json
import logging
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from http import HTTPStatus
from time import monotonic
from typing import cast

import httpx
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel

from src.config import FILAS_POR_PAGINA
from src.models import Parada, Ruta

logger = logging.getLogger(__name__)

#: Las rutas solo cambian al cargar el GTFS, una vez al día.
SEGUNDOS_CATALOGO = 600


class Tren(BaseModel):
    """Tren de un día en el trayecto buscado, tal como lo devuelve `buscar_trenes`."""

    codigo_tren: str
    fecha: date
    numero: str
    route_id: str | None
    subida: str
    bajada: str
    salida: datetime
    llegada: datetime
    delay_segundos: int | None
    cancelado: bool


class Busqueda(BaseModel):
    """Respuesta de `buscar_trenes`, sin los tramos: solo sirven para el mapa."""

    trenes: list[Tren]


class DiaCubierto(BaseModel):
    """Trenes que ya han debido salir un día y de cuántos se sabe algo."""

    fecha: date
    trenes: int
    con_datos: int


class Paso(BaseModel):
    """Paso programado por una parada y retraso al llegar, si se sabe."""

    parada_id: str
    llegada: datetime
    salida: datetime
    delay_segundos: int | None


class Punto(BaseModel):
    """Dónde estaba un vehículo en la última captura."""

    latitud: float
    longitud: float
    capturado_en: datetime


class Detalle(BaseModel):
    """Recorrido completo de un tren en un día."""

    route_id: str | None
    proxima_parada: str | None
    horarios: list[Paso]
    posiciones: list[Punto]


class CirculacionActual(BaseModel):
    """Lo que se sabe de un tren en circulación."""

    route_id: str | None
    con_datos: bool
    delay_segundos: int
    proxima_parada: str | None


class Vehiculo(Punto):
    """Vehículo en circulación; sin `circulaciones` si no está en los horarios publicados."""

    codigo_tren: str
    circulaciones: CirculacionActual | None


class Numero(BaseModel):
    """Código de tren."""

    codigo_tren: str


@dataclass(frozen=True)
class Catalogo:
    """Estaciones y rutas por su identificador."""

    paradas: Mapping[str, Parada]
    rutas: Mapping[str, Ruta]

    def nombre(self, parada_id: str) -> str:
        """Nombre de una estación, o su identificador si no se conoce."""
        parada = self.paradas.get(parada_id)
        return parada.nombre if parada else parada_id

    def buscar(self, texto: str) -> list[Parada]:
        """Estaciones que contienen todas las palabras; primero las que empiezan por ellas."""
        if texto.strip() in self.paradas:
            return [self.paradas[texto.strip()]]
        buscado = _normalizar(texto)
        encontradas = [
            parada
            for parada in self.paradas.values()
            if all(palabra in _normalizar(parada.nombre) for palabra in buscado.split())
        ]
        return sorted(
            encontradas,
            key=lambda p: (
                not _normalizar(p.nombre).startswith(buscado),
                # Atocha Cercanías, justo detrás de Puerta de Atocha, la de los AVE.
                p.nombre.replace("-Atocha ", "-Puerta de Atocha-"),
            ),
        )

    def tipos(self) -> list[str]:
        """Tipos de servicio que existen."""
        return sorted({ruta.tipo_servicio.upper() for ruta in self.rutas.values()})


def _normalizar(texto: str) -> str:
    """Texto sin tildes, mayúsculas ni guiones, para comparar nombres de estación."""
    sin_tildes = unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().replace("-", " ").replace("/", " ").split())


class ApiPublica:
    """Consultas a PostgREST a través de nginx.

    `visitante` es la IP de quien pregunta. Se reenvía para que nginx le aplique a él sus límites, y
    no a todos los agentes juntos.
    """

    def __init__(self, http: httpx.AsyncClient) -> None:
        """Prepara las consultas.

        Args:
            http: Cliente con la dirección de la API pública.
        """
        self._http: httpx.AsyncClient = http
        self._catalogo: Catalogo | None = None
        self._catalogo_leido: float = 0

    async def _leer(self, ruta: str, parametros: Mapping[str, str], visitante: str | None) -> bytes:
        """Hace un GET.

        Raises:
            ToolError: Si se ha pasado del límite o la API no responde, con lo que puede hacer.
        """
        cabeceras = {"X-Real-IP": visitante} if visitante else None
        try:
            respuesta = await self._http.get(ruta, params=parametros, headers=cabeceras)
            if respuesta.status_code == HTTPStatus.TOO_MANY_REQUESTS:
                raise ToolError("Demasiadas consultas seguidas. Espera 10 segundos y repite.")
            _ = respuesta.raise_for_status()
        except httpx.HTTPError as error:
            logger.exception("Fallo al leer %s", ruta)
            raise ToolError(
                "Open Tren no ha podido leer los datos. Prueba con un periodo más corto o dentro "
                + "de un minuto."
            ) from error
        return respuesta.content

    async def _filas[T: BaseModel](
        self, modelo: type[T], tabla: str, parametros: Mapping[str, str], visitante: str | None
    ) -> list[T]:
        """Lee todas las filas de una consulta, página a página."""
        filas: list[T] = []
        while True:
            pagina = {"limit": str(FILAS_POR_PAGINA), "offset": str(len(filas))}
            contenido = await self._leer(tabla, {**parametros, **pagina}, visitante)
            nuevas = cast(list[object], json.loads(contenido))
            filas += [modelo.model_validate(fila) for fila in nuevas]
            if len(nuevas) < FILAS_POR_PAGINA:
                return filas

    async def catalogo(self, visitante: str | None) -> Catalogo:
        """Estaciones y rutas, guardadas en memoria unos minutos."""
        if self._catalogo is None or monotonic() - self._catalogo_leido > SEGUNDOS_CATALOGO:
            paradas = await self._filas(Parada, "paradas", {"order": "parada_id"}, visitante)
            rutas = await self._filas(Ruta, "rutas", {"order": "route_id"}, visitante)
            self._catalogo = Catalogo(
                {p.parada_id: p for p in paradas}, {r.route_id: r for r in rutas}
            )
            self._catalogo_leido = monotonic()
        return self._catalogo

    async def buscar_trenes(
        self, desde: date, hasta: date, filtros: Mapping[str, str | None], visitante: str | None
    ) -> list[Tren]:
        """Trenes de un periodo. Los `filtros` son los parámetros opcionales de la función SQL."""
        parametros = {"p_desde": desde.isoformat(), "p_hasta": hasta.isoformat()}
        parametros |= {nombre: valor for nombre, valor in filtros.items() if valor}
        contenido = await self._leer("rpc/buscar_trenes", parametros, visitante)
        return Busqueda.model_validate_json(contenido).trenes

    async def cobertura(
        self, desde: date, hasta: date, visitante: str | None
    ) -> dict[date, DiaCubierto]:
        """De cuántos trenes hay datos cada día. Los días sin ningún tren guardado no están."""
        parametros = {"p_desde": desde.isoformat(), "p_hasta": hasta.isoformat()}
        dias = await self._filas(DiaCubierto, "rpc/cobertura", parametros, visitante)
        return {dia.fecha: dia for dia in dias}

    async def detalle(self, tren: Tren, visitante: str | None) -> tuple[Detalle, list[str]]:
        """Recorrido de un tren y los demás códigos con los que se vende."""
        fecha = f"eq.{tren.fecha.isoformat()}"
        seleccion = (
            "route_id,proxima_parada,"
            "horarios(parada_id,llegada,salida,delay_segundos),"
            "posiciones(latitud,longitud,capturado_en)"
        )
        detalles = await self._filas(
            Detalle,
            "circulaciones",
            {
                "select": seleccion,
                "codigo_tren": f"eq.{tren.codigo_tren}",
                "fecha": fecha,
                "horarios.order": "orden",
            },
            visitante,
        )
        otros = await self._filas(
            Numero,
            "circulaciones",
            {
                "select": "codigo_tren",
                "principal": f"eq.{tren.codigo_tren}",
                "fecha": fecha,
                "order": "codigo_tren",
            },
            visitante,
        )
        return detalles[0], [tren.codigo_tren, *(otro.codigo_tren for otro in otros)]

    async def vehiculos(self, visitante: str | None) -> list[Vehiculo]:
        """Todos los vehículos en circulación."""
        seleccion = (
            "codigo_tren,latitud,longitud,capturado_en,"
            "circulaciones(route_id,con_datos,delay_segundos,proxima_parada)"
        )
        return await self._filas(
            Vehiculo, "posiciones", {"select": seleccion, "order": "vehiculo_id"}, visitante
        )
