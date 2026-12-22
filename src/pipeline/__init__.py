"""Operaciones de ingesta reutilizables por los scripts y el programador."""

from src.pipeline.avisos import capturar_avisos
from src.pipeline.gtfs_estatico import (
    actualizar_gtfs,
    cargar_gtfs_completo,
    cargar_gtfs_incremental,
    descargar_gtfs,
    extraer_gtfs,
    guardar_gtfs,
)
from src.pipeline.posiciones import capturar_posiciones
from src.pipeline.tiempo_real import (
    ResultadoTiempoReal,
    capturar_tiempo_real,
    descargar_tiempo_real,
    procesar_tiempo_real,
)

__all__ = [
    "ResultadoTiempoReal",
    "actualizar_gtfs",
    "capturar_avisos",
    "capturar_posiciones",
    "capturar_tiempo_real",
    "cargar_gtfs_completo",
    "cargar_gtfs_incremental",
    "descargar_gtfs",
    "descargar_tiempo_real",
    "extraer_gtfs",
    "guardar_gtfs",
    "procesar_tiempo_real",
]
