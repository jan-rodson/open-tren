"""Lectura del GTFS estático de Renfe: rutas, estaciones y viajes programados."""

import csv
import io
import zipfile
from collections import defaultdict
from collections.abc import Collection, Iterator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import NamedTuple

from src.models import Horario, Parada, Ruta, Viaje
from src.processors.trip_id import extraer_codigo

DIAS_SEMANA = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


class Gtfs(NamedTuple):
    """Lo que se usa de un GTFS."""

    rutas: list[Ruta]
    paradas: list[Parada]
    #: Uno por cada día en que circula cada tren, ordenados por fecha.
    viajes: list[Viaje]


def leer_gtfs(ruta: Path, desde: date = date.min, hasta: date = date.max) -> Gtfs:
    """Lee un GTFS comprimido.

    Args:
        ruta: Archivo ZIP con las tablas.
        desde: Primer día de los viajes; por defecto, el primero del GTFS.
        hasta: Último día, incluido; por defecto, el último del GTFS.

    Raises:
        KeyError: Si falta una tabla, una columna o los horarios de un viaje.
        ValueError: Si no se entiende un dato o no circula ningún tren en esos días.
    """
    with zipfile.ZipFile(ruta) as feed:
        dias = _dias_por_servicio(feed, desde, hasta)
        trips = list(_filas(feed, "trips.txt"))
        # El primer viaje de cada ruta da su origen y su destino.
        ejemplos = {trip["route_id"]: trip["trip_id"] for trip in reversed(trips)}
        circulan = {trip["trip_id"] for trip in trips if dias.get(trip["service_id"])}
        horarios = _horarios(feed, circulan | set(ejemplos.values()))
        paradas = [
            Parada(
                parada_id=fila["stop_id"],
                nombre=fila["stop_name"],
                latitud=float(fila["stop_lat"]),
                longitud=float(fila["stop_lon"]),
            )
            for fila in _filas(feed, "stops.txt")
        ]
        nombres = {parada.parada_id: parada.nombre for parada in paradas}
        rutas = [
            Ruta(
                route_id=fila["route_id"],
                tipo_servicio=fila["route_short_name"],
                origen_nombre=nombres.get(recorrido[0].parada_id, recorrido[0].parada_id),
                destino_nombre=nombres.get(recorrido[-1].parada_id, recorrido[-1].parada_id),
            )
            for fila in _filas(feed, "routes.txt")
            if (recorrido := horarios.get(ejemplos.get(fila["route_id"], "")))
        ]

    viajes = [
        Viaje(
            trip_id=trip["trip_id"],
            codigo_tren=extraer_codigo(trip["trip_id"]),
            fecha=dia,
            route_id=trip["route_id"],
            horarios=horarios[trip["trip_id"]],
        )
        for trip in trips
        for dia in dias.get(trip["service_id"], ())
    ]
    if not viajes:
        raise ValueError(f"No circula ningún tren entre {desde} y {hasta} en {ruta.name}")
    return Gtfs(rutas, paradas, sorted(viajes, key=lambda viaje: (viaje.fecha, viaje.codigo_tren)))


def segundos_gtfs(hora: str) -> int:
    """Segundos desde el inicio del día de servicio de una hora `H:MM:SS`, que puede pasar de 24."""
    horas, minutos, segundos = map(int, hora.split(":"))
    return horas * 3600 + minutos * 60 + segundos


def _filas(feed: zipfile.ZipFile, tabla: str) -> Iterator[dict[str, str]]:
    """Filas de una tabla. Renfe rellena con espacios la última columna."""
    with feed.open(tabla) as archivo:
        lector = csv.reader(io.TextIOWrapper(archivo, encoding="utf-8-sig", newline=""))
        columnas = [columna.strip() for columna in next(lector)]
        for fila in filter(None, lector):  # Una línea en blanco es una fila vacía.
            yield dict(zip(columnas, map(str.strip, fila), strict=True))


def _fecha(texto: str) -> date:
    """Fecha de un texto `YYYYMMDD`."""
    return datetime.strptime(texto, "%Y%m%d").date()


def _dias_por_servicio(feed: zipfile.ZipFile, desde: date, hasta: date) -> dict[str, set[date]]:
    """Días de un periodo en que circula cada servicio, según el calendario y sus excepciones.

    Un GTFS puede traer solo una de las dos tablas.
    """
    tablas = feed.namelist()
    dias: defaultdict[str, set[date]] = defaultdict(set)
    if "calendar.txt" in tablas:
        for fila in _filas(feed, "calendar.txt"):
            dia = max(_fecha(fila["start_date"]), desde)
            ultimo = min(_fecha(fila["end_date"]), hasta)
            while dia <= ultimo:
                if fila[DIAS_SEMANA[dia.weekday()]] == "1":
                    dias[fila["service_id"]].add(dia)
                dia += timedelta(days=1)

    if "calendar_dates.txt" in tablas:
        for fila in _filas(feed, "calendar_dates.txt"):
            dia = _fecha(fila["date"])
            if desde <= dia <= hasta:
                if fila["exception_type"] == "1":
                    dias[fila["service_id"]].add(dia)
                else:
                    dias[fila["service_id"]].discard(dia)
    return dias


def _horarios(feed: zipfile.ZipFile, trip_ids: Collection[str]) -> dict[str, tuple[Horario, ...]]:
    """Paradas de unos viajes, en orden y numeradas desde 1."""
    pasos: defaultdict[str, list[tuple[int, str, str, str]]] = defaultdict(list)
    for fila in _filas(feed, "stop_times.txt"):
        llegada, salida = fila["arrival_time"], fila["departure_time"]
        # Si falta una de las dos horas vale la otra; sin ninguna, el tren no tiene hora publicada.
        if fila["trip_id"] in trip_ids and (llegada or salida):
            pasos[fila["trip_id"]].append(
                (int(fila["stop_sequence"]), fila["stop_id"], llegada or salida, salida or llegada)
            )
    return {
        trip_id: tuple(
            Horario(
                orden=orden,
                parada_id=parada_id,
                llegada=segundos_gtfs(llegada),
                salida=segundos_gtfs(salida),
            )
            for orden, (_, parada_id, llegada, salida) in enumerate(sorted(suyos), start=1)
        )
        for trip_id, suyos in pasos.items()
    }
