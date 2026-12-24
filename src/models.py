"""Datos de Renfe ya interpretados."""

from datetime import date

from pydantic import BaseModel


class Ruta(BaseModel):
    """Ruta con los nombres de su primera y su última estación."""

    route_id: str
    tipo_servicio: str
    origen_nombre: str
    destino_nombre: str


class Parada(BaseModel):
    """Estación o apeadero."""

    parada_id: str
    nombre: str
    latitud: float
    longitud: float


class Horario(BaseModel):
    """Paso programado de un viaje por una parada.

    Las horas son segundos desde el inicio del día de servicio: pueden pasar de 24 horas.
    """

    orden: int
    parada_id: str
    llegada: int
    salida: int


class Viaje(BaseModel):
    """Circulación programada de un tren en un día de servicio.

    La identifican `codigo_tren` y `fecha`; el `trip_id` cambia con cada GTFS publicado.
    """

    trip_id: str
    codigo_tren: str
    fecha: date
    route_id: str
    horarios: tuple[Horario, ...]


class Actualizacion(BaseModel):
    """Lo que dice el feed de retrasos de un tren."""

    codigo_tren: str
    #: `None` si no lo dice, como en los cancelados.
    delay_segundos: int | None = None
    cancelado: bool = False
    #: Parada a la que se refiere el retraso.
    proxima_parada: str | None = None


class Posicion(BaseModel):
    """Situación de un vehículo en el feed de posiciones."""

    vehiculo_id: str
    codigo_tren: str
    latitud: float
    longitud: float
    #: `STOPPED_AT`, `IN_TRANSIT_TO` o `INCOMING_AT`.
    estado: str | None = None
    #: Parada en la que está o a la que se dirige.
    parada_id: str | None = None
