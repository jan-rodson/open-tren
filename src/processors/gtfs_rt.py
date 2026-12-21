"""Parser del feed GTFS-RT de Renfe."""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, cast
from zoneinfo import ZoneInfo

from src.models import Actualizacion
from src.processors.trip_id import extraer_fecha

logger = logging.getLogger(__name__)

ZONA_HORARIA = ZoneInfo("Europe/Madrid")

#: Hora local (Madrid) a partir de la cual los viajes del día anterior ya han terminado.
HORA_FIN_SERVICIO = 6


class GtfsRtLoader:
    """Parser de un feed GTFS-RT de Renfe."""

    def __init__(self, gtfs_rt_path: Path) -> None:
        """Inicializa el parser.

        Args:
            gtfs_rt_path: Path al archivo GTFS-RT.

        Raises:
            FileNotFoundError: Si el archivo no existe.
        """
        self.gtfs_rt_path = gtfs_rt_path
        self._validar_archivo()

    def _validar_archivo(self) -> None:
        """Valida que existe el archivo GTFS-RT.

        Raises:
            FileNotFoundError: Si el archivo no existe.
        """
        if not self.gtfs_rt_path.exists():
            raise FileNotFoundError(f"Archivo GTFS-RT no encontrado: {self.gtfs_rt_path}")

    def cargar_actualizaciones(self) -> list[Actualizacion]:
        """Carga actualizaciones desde un archivo GTFS-RT.

        Returns:
            Lista de Actualizacion con los delays de cada viaje.

        Raises:
            FileNotFoundError: Si el archivo no existe.
            ValueError: Si el archivo no es un JSON válido.
        """
        with open(self.gtfs_rt_path, encoding="utf-8") as f:
            data = cast(dict[str, Any], json.load(f))
        return self.parsear_feed(data)

    @staticmethod
    def parsear_feed(data: dict[str, Any]) -> list[Actualizacion]:
        """Convierte un feed GTFS-RT en la lista de actualizaciones de sus viajes.

        Las entidades sin `tripUpdate` o sin `trip.tripId` se descartan con un aviso; el
        resto se convierte en una `Actualizacion`.

        Args:
            data: Feed GTFS-RT ya parseado a diccionario.

        Returns:
            Lista de Actualizacion con los delays de cada viaje.
        """
        entidades = data.get("entity", [])
        actualizaciones: list[Actualizacion] = []

        for entidad in entidades:
            try:
                actualizacion = GtfsRtLoader._procesar_entidad(entidad)
                if actualizacion:
                    actualizaciones.append(actualizacion)
            except (KeyError, TypeError, ValueError) as e:
                logger.warning("Entidad inválida: %s", e)
                continue

        logger.info(
            "Parseadas %d actualizaciones de %d entidades",
            len(actualizaciones),
            len(entidades),
        )
        return actualizaciones

    @staticmethod
    def _procesar_entidad(entidad: dict[str, Any]) -> Actualizacion | None:
        """Procesa una entidad del feed GTFS-RT.

        Args:
            entidad: Diccionario con una entidad GTFS-RT.

        Returns:
            Actualizacion si la entidad es válida, None si no tiene tripUpdate.

        Raises:
            ValueError: Si la entidad tiene datos inválidos.
        """
        trip_update = entidad.get("tripUpdate")
        if not trip_update:
            return None

        trip = trip_update.get("trip", {})
        if not trip:
            raise ValueError("tripUpdate no contiene 'trip'")

        trip_id = trip.get("tripId")
        if not trip_id:
            raise ValueError("trip no contiene 'tripId'")

        schedule_relationship = trip.get("scheduleRelationship", "SCHEDULED")

        delay = trip_update.get("delay", 0)
        if delay is None:
            # Una cancelación no necesita retraso para ser válida.
            if schedule_relationship != "CANCELED":
                return None
            delay = 0

        return Actualizacion(
            trip_id=trip_id,
            delay_segundos=delay,
            schedule_relationship=schedule_relationship,
        )


def trip_ids_presentes(data: dict[str, Any]) -> set[str]:
    """`trip_id` de todos los viajes que aparecen en el feed.

    Incluye los que no traen un retraso interpretable: aunque no den lugar a una
    `Actualizacion`, siguen en el feed y no deben tratarse como ausentes.

    Args:
        data: Feed GTFS-RT ya parseado a diccionario.
    """
    presentes: set[str] = set()
    entidades = cast(list[dict[str, Any]], data.get("entity") or [])
    for entidad in entidades:
        trip_update = cast(dict[str, Any], entidad.get("tripUpdate") or {})
        trip = cast(dict[str, Any], trip_update.get("trip") or {})
        if trip_id := trip.get("tripId"):
            presentes.add(str(trip_id))
    return presentes


def es_vigente(actualizacion: Actualizacion, ahora: datetime) -> bool:
    """Comprueba si una actualización corresponde a un servicio que puede seguir en curso.

    Args:
        actualizacion: Actualización de un viaje.
        ahora: Instante de la captura, con zona horaria.

    Returns:
        True si el viaje es de hoy o, siendo de ayer, aún puede circular después de
        medianoche. Las que no tienen fecha interpretable se conservan.
    """
    fecha = extraer_fecha(actualizacion.trip_id)
    if fecha is None:
        return True

    local = ahora.astimezone(ZONA_HORARIA)
    if fecha == local.date():
        return True
    return fecha == local.date() - timedelta(days=1) and local.hour < HORA_FIN_SERVICIO


def filtrar_vigentes(
    actualizaciones: list[Actualizacion], ahora: datetime
) -> tuple[list[Actualizacion], list[Actualizacion]]:
    """Separa las actualizaciones de servicios que pueden seguir en curso.

    El feed de Renfe sigue publicando viajes terminados durante uno o dos días (ver
    `docs/investigacion/informe-gtfs-rt-renfe.md`). Aplicar esos retrasos reescribe el
    resultado final de viajes pasados, así que se descartan.

    Args:
        actualizaciones: Actualizaciones parseadas del feed.
        ahora: Instante de la captura, con zona horaria.

    Returns:
        Tupla `(vigentes, obsoletas)`.
    """
    vigentes = [a for a in actualizaciones if es_vigente(a, ahora)]
    obsoletas = [a for a in actualizaciones if not es_vigente(a, ahora)]

    if obsoletas:
        logger.info(
            "Descartadas %d actualizaciones de servicios finalizados (%d vigentes)",
            len(obsoletas),
            len(vigentes),
        )
    return vigentes, obsoletas
