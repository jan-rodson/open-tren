from datetime import date, time

from pydantic import BaseModel


class Ruta(BaseModel):
    """Ruta con origen y destino como texto."""

    route_id: str
    tipo_servicio: str
    origen_nombre: str
    destino_nombre: str


class Parada(BaseModel):
    """Estación o apeadero con sus coordenadas."""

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
    """Circulación de un tren en un día de servicio, con datos estáticos y dinámicos.

    La identifican `codigo_tren` y `fecha`; el `trip_id` cambia con cada GTFS publicado.
    """

    trip_id: str
    codigo_tren: str
    fecha: date
    route_id: str

    # Horarios específicos del viaje
    hora_salida: time
    hora_llegada: time

    # Delay (dinámico, desde GTFS-RT)
    delay_segundos: int

    # Paradas del recorrido, en orden
    horarios: tuple[Horario, ...] = ()


class Posicion(BaseModel):
    """Posición de un vehículo en el feed VehiclePositions."""

    vehiculo_id: str
    trip_id: str
    latitud: float
    longitud: float
    #: `STOPPED_AT`, `IN_TRANSIT_TO` o `INCOMING_AT`.
    estado: str | None = None
    #: Parada en la que está o a la que se dirige.
    parada_id: str | None = None


class Actualizacion(BaseModel):
    """Actualización de tiempo real de GTFS-RT."""

    trip_id: str
    delay_segundos: int
    schedule_relationship: str
    #: Próxima parada, a la que se refiere el retraso.
    proxima_parada: str | None = None

    @property
    def cancelado(self) -> bool:
        """Si el feed marca el viaje como cancelado."""
        return self.schedule_relationship == "CANCELED"
