"""Escritura en la base de lo que captura la ingesta, con las funciones de `supabase/migrations`."""

from collections.abc import Collection, Sequence
from datetime import date, datetime, timedelta
from itertools import groupby
from typing import LiteralString, cast

import psycopg
from psycopg.types.json import Jsonb

from src.models import Actualizacion, Posicion, Viaje
from src.processors.gtfs_static import Gtfs

GUARDAR_RUTA = """
insert into public.rutas (route_id, tipo_servicio, origen_nombre, destino_nombre)
values (%(route_id)s, %(tipo_servicio)s, %(origen_nombre)s, %(destino_nombre)s)
on conflict (route_id) do update
set tipo_servicio = excluded.tipo_servicio,
    origen_nombre = excluded.origen_nombre,
    destino_nombre = excluded.destino_nombre
"""

GUARDAR_PARADA = """
insert into public.paradas (parada_id, nombre, latitud, longitud)
values (%(parada_id)s, %(nombre)s, %(latitud)s, %(longitud)s)
on conflict (parada_id) do update
set nombre = excluded.nombre, latitud = excluded.latitud, longitud = excluded.longitud
"""


class Almacen:
    """Base de datos de la ingesta. Cada llamada abre su conexión: hay unas pocas por minuto."""

    def __init__(self, url: str) -> None:
        """Guarda la dirección de la base, sin conectar todavía.

        Args:
            url: Dirección de PostgreSQL con permiso para escribir.
        """
        self._url = url

    def cargar_gtfs(self, gtfs: Gtfs) -> None:
        """Guarda las rutas, las estaciones y la programación de cada día que traiga el GTFS.

        La programación nueva de un día sustituye a la que hubiera. Los trenes que siguen en ella
        conservan su retraso y los que ya no están se borran, salvo que se haya sabido de ellos.
        """
        with self._conectar() as conn, conn.cursor() as cursor:
            # Los viajes van al final: dependen de las rutas y de las estaciones.
            cursor.executemany(GUARDAR_RUTA, [ruta.model_dump() for ruta in gtfs.rutas])
            cursor.executemany(GUARDAR_PARADA, [parada.model_dump() for parada in gtfs.paradas])
            for dia, grupo in groupby(gtfs.viajes, key=lambda viaje: viaje.fecha):
                viajes = list(grupo)
                circulaciones = [_circulacion(viaje) for viaje in viajes]
                horarios = [
                    {"codigo_tren": viaje.codigo_tren, **horario.model_dump()}
                    for viaje in viajes
                    for horario in viaje.horarios
                ]
                cursor.execute(
                    "select public.cargar_dia(%s, %s, %s)",
                    (dia, Jsonb(circulaciones), Jsonb(horarios)),
                )

    def actualizar_retrasos(
        self, actualizaciones: Sequence[Actualizacion], instante: datetime
    ) -> int:
        """Aplica una captura de retrasos y la guarda en el histórico.

        Va toda en una llamada: si el feed trae a la vez el retraso y la cancelación de un tren, la
        base tiene que ver ambos para decidir.

        Returns:
            Número de trenes que han cambiado.
        """
        filas = [actualizacion.model_dump() for actualizacion in actualizaciones]
        return self._llamar("select public.actualizar_delays(%s, %s)", Jsonb(filas), instante)

    def reiniciar_ausentes(self, presentes: Collection[str], instante: datetime) -> int:
        """Pone a cero el retraso de los trenes que siguen sin aparecer en el feed.

        Args:
            presentes: Códigos de todos los trenes del feed.
            instante: Momento de la captura.

        Returns:
            Número de retrasos puestos a cero.
        """
        return self._llamar(
            "select public.reiniciar_delays_ausentes(%s, %s)", list(presentes), instante
        )

    def actualizar_posiciones(self, posiciones: Sequence[Posicion], instante: datetime) -> int:
        """Sustituye las posiciones por las de esta captura.

        Returns:
            Número de vehículos en circulación.
        """
        filas = [posicion.model_dump() for posicion in posiciones]
        return self._llamar("select public.actualizar_posiciones(%s, %s)", Jsonb(filas), instante)

    def calcular_retrasos(self, dia: date) -> int:
        """Calcula con cuánto retraso llegó cada tren de un día a cada parada.

        De ahí salen las líneas del mapa y las búsquedas entre dos paradas.

        Returns:
            Número de paradas que han cambiado.
        """
        return self._llamar("select public.calcular_retrasos(%s)", dia)

    def _conectar(self) -> psycopg.Connection[tuple[object, ...]]:
        """Abre una conexión en la que cada sentencia es una transacción.

        Si la base desaparece a mitad de una consulta, falla en un minuto. Sin esos límites, toda la
        ingesta se quedaría esperando.
        """
        return psycopg.connect(
            self._url,
            autocommit=True,
            connect_timeout=10,
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=3,
            tcp_user_timeout=60_000,
        )

    def _llamar(self, consulta: LiteralString, *parametros: object) -> int:
        """Ejecuta una función de la base que devuelve un número."""
        with self._conectar() as conn:
            fila = conn.execute(consulta, parametros).fetchone()
        assert fila is not None
        return cast(int, fila[0])


def _circulacion(viaje: Viaje) -> dict[str, str]:
    """Fila de `circulaciones`, con las horas de reloj aunque el viaje pase de medianoche."""

    def hora(segundos: int) -> str:
        return str(timedelta(seconds=segundos % 86400))

    return {
        "codigo_tren": viaje.codigo_tren,
        "trip_id": viaje.trip_id,
        "route_id": viaje.route_id,
        "hora_salida": hora(viaje.horarios[0].salida),
        "hora_llegada": hora(viaje.horarios[-1].llegada),
    }
