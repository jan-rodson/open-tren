"""Cliente para Supabase.

Reemplaza el uso de asyncpg para guardar datos en Supabase.
"""

import os
from typing import Any

from supabase import Client, create_client

from src.models import Actualizacion, Ruta, Viaje


class SupabaseStorage:
    """Cliente de almacenamiento para Supabase."""

    def __init__(self, url: str | None = None, key: str | None = None):
        """Inicializa el cliente Supabase.

        Args:
            url: URL de Supabase. Si no se proporciona, usa SUPABASE_URL del env.
            key: API key de Supabase. Si no se proporciona, usa SUPABASE_KEY del env.
        """
        self.url = url or os.environ.get("SUPABASE_URL", "")
        self.key = key or os.environ.get("SUPABASE_KEY", "")

        if not self.url or not self.key:
            raise ValueError(
                "Se requiere SUPABASE_URL y SUPABASE_KEY. "
                "Configura las variables de entorno o pasa los parámetros."
            )

        self.client: Client = create_client(self.url, self.key)

    def upsert_rutas(self, rutas: list[Ruta], batch_size: int = 1000) -> int:
        """Inserta o actualiza rutas en Supabase.

        Args:
            rutas: Lista de rutas a insertar/actualizar.
            batch_size: Tamaño del lote para upsert.

        Returns:
            Número de rutas procesadas.
        """
        if not rutas:
            return 0

        total = 0
        for i in range(0, len(rutas), batch_size):
            batch = rutas[i : i + batch_size]
            data = [
                {
                    "route_id": r.route_id,
                    "tipo_servicio": r.tipo_servicio,
                    "origen_nombre": r.origen_nombre,
                    "destino_nombre": r.destino_nombre,
                }
                for r in batch
            ]

            result = self.client.table("rutas").upsert(data, on_conflict="route_id").execute()
            total += len(result.data) if result.data else 0

        return total

    def upsert_circulaciones(self, viajes: list[Viaje], batch_size: int = 1000) -> int:
        """Inserta o actualiza circulaciones en Supabase.

        Args:
            viajes: Lista de viajes a insertar/actualizar.
            batch_size: Tamaño del lote para upsert.

        Returns:
            Número de viajes procesados.
        """
        if not viajes:
            return 0

        total = 0
        for i in range(0, len(viajes), batch_size):
            batch = viajes[i : i + batch_size]
            data = [
                {
                    "trip_id": v.trip_id,
                    "codigo_tren": v.codigo_tren,
                    "fecha": v.fecha.isoformat() if v.fecha else None,
                    "route_id": v.route_id,
                    "hora_salida": v.hora_salida.isoformat() if v.hora_salida else None,
                    "hora_llegada": v.hora_llegada.isoformat() if v.hora_llegada else None,
                    "delay_segundos": v.delay_segundos,
                }
                for v in batch
            ]

            result = (
                self.client.table("circulaciones").upsert(data, on_conflict="trip_id").execute()
            )
            total += len(result.data) if result.data else 0

        return total

    def update_delays(self, actualizaciones: list[Actualizacion], batch_size: int = 1000) -> int:
        """Actualiza los delays de circulaciones existentes.

        Args:
            actualizaciones: Lista de actualizaciones con nuevos delays.
            batch_size: Tamaño del lote para updates.

        Returns:
            Número de actualizaciones procesadas.
        """
        if not actualizaciones:
            return 0

        total = 0
        for i in range(0, len(actualizaciones), batch_size):
            batch = actualizaciones[i : i + batch_size]

            # Supabase no tiene update masivo directo, usamos upsert
            data = [
                {
                    "trip_id": a.trip_id,
                    "delay_segundos": a.delay_segundos,
                }
                for a in batch
            ]

            result = (
                self.client.table("circulaciones").upsert(data, on_conflict="trip_id").execute()
            )
            total += len(result.data) if result.data else 0

        return total

    def obtener_por_filtros(
        self,
        fecha_desde: str,
        fecha_hasta: str,
        tipo_servicio: str | None = None,
        origen: str | None = None,
        destino: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Obtiene circulaciones filtradas.

        Args:
            fecha_desde: Fecha inicial (YYYY-MM-DD).
            fecha_hasta: Fecha final (YYYY-MM-DD).
            tipo_servicio: Filtrar por tipo de servicio (opcional).
            origen: Filtrar por estación origen (opcional).
            destino: Filtrar por estación destino (opcional).
            limit: Límite de resultados.
            offset: Offset para paginación.

        Returns:
            Lista de circulaciones como diccionarios.
        """
        query = (
            self.client.table("circulaciones")
            .select("*, rutas(*)")
            .gte("fecha", fecha_desde)
            .lte("fecha", fecha_hasta)
        )

        if tipo_servicio:
            query = query.eq("rutas.tipo_servicio", tipo_servicio)

        # Nota: origen/destino requieren join con rutas
        # La query con select("*, rutas(*)") ya incluye los datos de la ruta

        result = query.limit(limit).offset(offset).execute()
        return result.data if result.data else []


class DryRunStorage:
    """Modo dry-run: simula operaciones sin tocar la BD."""

    def __init__(self) -> None:
        """Inicializa el modo dry-run."""
        self.operations: list[dict[str, Any]] = []

    def upsert_rutas(self, rutas: list[Ruta], batch_size: int = 1000) -> int:
        """Simula upsert de rutas."""
        if not rutas:
            return 0
        self.operations.append(
            {
                "operation": "upsert_rutas",
                "count": len(rutas),
                "sample": rutas[0].model_dump() if rutas else None,
            }
        )
        return len(rutas)

    def upsert_circulaciones(self, viajes: list[Viaje], batch_size: int = 1000) -> int:
        """Simula upsert de circulaciones."""
        if not viajes:
            return 0
        self.operations.append(
            {
                "operation": "upsert_circulaciones",
                "count": len(viajes),
                "sample": viajes[0].model_dump() if viajes else None,
            }
        )
        return len(viajes)

    def update_delays(self, actualizaciones: list[Actualizacion], batch_size: int = 1000) -> int:
        """Simula update de delays."""
        if not actualizaciones:
            return 0
        self.operations.append(
            {
                "operation": "update_delays",
                "count": len(actualizaciones),
                "sample": actualizaciones[0].model_dump() if actualizaciones else None,
            }
        )
        return len(actualizaciones)

    def obtener_por_filtros(self, **kwargs: Any) -> list[dict[str, Any]]:
        """Simula obtención de datos."""
        return []

    def print_summary(self) -> None:
        """Imprime resumen de operaciones simuladas."""
        print("\n=== DRY RUN SUMMARY ===")
        for op in self.operations:
            print(f"  {op['operation']}: {op['count']} registros")
            if op.get("sample"):
                print(f"    Sample: {op['sample']}")
        print("=======================\n")
