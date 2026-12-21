"""Cliente de almacenamiento en Supabase.

Escribe y lee las tablas `rutas` y `circulaciones` definidas en `supabase/migrations`.
"""

import logging
import os
from collections.abc import Collection, Iterator, Sequence
from datetime import datetime
from typing import Any, Protocol, cast

from src.models import Actualizacion, Ruta, Viaje
from supabase import Client, create_client

logger = logging.getLogger(__name__)

TAMANO_LOTE = 1000


class Almacenamiento(Protocol):
    """Operaciones de persistencia que necesita el pipeline."""

    def upsert_rutas(self, rutas: Sequence[Ruta]) -> int: ...

    def upsert_circulaciones(self, viajes: Sequence[Viaje]) -> int: ...

    def update_delays(self, actualizaciones: Sequence[Actualizacion]) -> int: ...

    def reiniciar_ausentes(self, presentes: Collection[str], ahora: datetime) -> int: ...


def _lotes[T](elementos: Sequence[T], tamano: int | None = None) -> Iterator[Sequence[T]]:
    """Divide una secuencia en lotes de `tamano` elementos (por defecto, `TAMANO_LOTE`)."""
    tamano = TAMANO_LOTE if tamano is None else tamano
    for inicio in range(0, len(elementos), tamano):
        yield elementos[inicio : inicio + tamano]


class SupabaseStorage:
    """Almacenamiento en Supabase con la clave `service_role` (única que puede escribir)."""

    url: str
    key: str
    client: Client

    def __init__(
        self,
        url: str | None = None,
        key: str | None = None,
        client: Client | None = None,
    ) -> None:
        """Inicializa el cliente.

        Args:
            url: URL de Supabase. Si no se pasa, se usa `SUPABASE_URL` del entorno.
            key: Clave con rol `service_role`. Si no se pasa, se usa `SUPABASE_KEY`.
            client: Cliente de supabase-py ya construido (útil en tests); si se pasa, se
                ignora el resto.

        Raises:
            ValueError: Si falta la URL o la clave y no se pasó `client`.
        """
        if client is not None:
            self.client = client
            self.url = ""
            self.key = ""
            return

        self.url = url or os.environ.get("SUPABASE_URL", "")
        self.key = key or os.environ.get("SUPABASE_KEY", "")
        if not self.url or not self.key:
            raise ValueError(
                "Se requiere SUPABASE_URL y SUPABASE_KEY. Configúralas en el entorno "
                "(o en .env.local) o pásalas como parámetros."
            )
        self.client = create_client(self.url, self.key)

    def upsert_rutas(self, rutas: Sequence[Ruta]) -> int:
        """Inserta o actualiza rutas por `route_id`.

        Returns:
            Número de rutas procesadas.
        """
        total = 0
        for lote in _lotes(rutas):
            datos = [r.model_dump() for r in lote]
            resultado = self.client.table("rutas").upsert(datos, on_conflict="route_id").execute()
            total += len(resultado.data or [])
        return total

    def upsert_circulaciones(self, viajes: Sequence[Viaje]) -> int:
        """Inserta o actualiza los datos estáticos de los viajes por `trip_id`.

        No envía `delay_segundos`: los viajes nuevos toman el valor por defecto (0) y los
        existentes conservan el retraso que ya han recibido del tiempo real.

        Returns:
            Número de viajes procesados.
        """
        total = 0
        for lote in _lotes(viajes):
            datos = [
                {
                    "trip_id": v.trip_id,
                    "codigo_tren": v.codigo_tren,
                    "fecha": v.fecha.isoformat(),
                    "route_id": v.route_id,
                    "hora_salida": v.hora_salida.isoformat(),
                    "hora_llegada": v.hora_llegada.isoformat(),
                }
                for v in lote
            ]
            resultado = (
                self.client.table("circulaciones").upsert(datos, on_conflict="trip_id").execute()
            )
            total += len(resultado.data or [])
        return total

    def update_delays(self, actualizaciones: Sequence[Actualizacion]) -> int:
        """Actualiza el retraso y la cancelación de los viajes existentes.

        Llama a la función `actualizar_delays` de la base, que solo toca viajes que ya
        existen (un trip desconocido no crea una fila vacía) y no reescribe filas cuyo
        estado no cambia. Si un viaje aparece varias veces, gana la última actualización,
        salvo que alguna lo cancele: Renfe publica a la vez el retraso previo y la
        cancelación, sin un orden garantizado.

        Returns:
            Número de viajes modificados.
        """
        cancelados = {a.trip_id for a in actualizaciones if a.cancelado}
        ultimo_retraso: dict[str, int] = {a.trip_id: a.delay_segundos for a in actualizaciones}
        elementos = [
            {
                "trip_id": trip_id,
                "delay_segundos": 0 if trip_id in cancelados else delay,
                "cancelado": trip_id in cancelados,
            }
            for trip_id, delay in ultimo_retraso.items()
        ]

        total = 0
        for lote in _lotes(elementos):
            resultado = self.client.rpc("actualizar_delays", {"p_actualizaciones": lote}).execute()
            total += cast(int | None, resultado.data) or 0
        return total

    def reiniciar_ausentes(self, presentes: Collection[str], ahora: datetime) -> int:
        """Pone a cero el retraso de los viajes que faltan del feed dos capturas seguidas.

        Llama a la función `reiniciar_delays_ausentes` de la base. La primera ausencia tiene
        que ocurrir antes de la llegada programada y solo se anota; quien falta por primera
        vez después conserva su último retraso.

        Args:
            presentes: `trip_id` de todos los viajes del feed.
            ahora: Instante de la captura, con zona horaria.

        Returns:
            Número de retrasos puestos a cero.
        """
        # Una sola llamada: por lotes, cada uno vería como ausentes los viajes de los demás.
        parametros = {"p_presentes": sorted(presentes), "p_ahora": ahora.isoformat()}
        resultado = self.client.rpc("reiniciar_delays_ausentes", parametros).execute()
        return cast(int | None, resultado.data) or 0

    def obtener_por_filtros(
        self,
        fecha_desde: str,
        fecha_hasta: str,
        *,
        tipo_servicio: str | None = None,
        origen: str | None = None,
        destino: str | None = None,
        limite: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Obtiene circulaciones con su ruta entre dos fechas.

        Args:
            fecha_desde: Fecha inicial (YYYY-MM-DD), incluida.
            fecha_hasta: Fecha final (YYYY-MM-DD), incluida.
            tipo_servicio: Filtra por tipo de servicio exacto.
            origen: Filtra por texto contenido en el nombre del origen.
            destino: Filtra por texto contenido en el nombre del destino.
            limite: Número máximo de filas.
            offset: Fila a partir de la cual se devuelve (paginación).

        Returns:
            Lista de circulaciones; cada una lleva su ruta en la clave `rutas`.
        """
        consulta = (
            self.client.table("circulaciones")
            .select("*, rutas!inner(*)")
            .gte("fecha", fecha_desde)
            .lte("fecha", fecha_hasta)
        )
        if tipo_servicio:
            consulta = consulta.eq("rutas.tipo_servicio", tipo_servicio)
        if origen:
            consulta = consulta.ilike("rutas.origen_nombre", f"%{origen}%")
        if destino:
            consulta = consulta.ilike("rutas.destino_nombre", f"%{destino}%")

        resultado = (
            consulta.order("fecha")
            .order("hora_salida")
            .range(offset, offset + limite - 1)
            .execute()
        )
        return cast(list[dict[str, Any]], resultado.data)


class DryRunStorage:
    """Modo dry-run: registra las operaciones sin tocar la base."""

    def __init__(self) -> None:
        """Inicializa el registro de operaciones."""
        self.operaciones: list[dict[str, Any]] = []

    def upsert_rutas(self, rutas: Sequence[Ruta]) -> int:
        """Registra un upsert de rutas y devuelve cuántas habría procesado."""
        return self._registrar("upsert_rutas", rutas)

    def upsert_circulaciones(self, viajes: Sequence[Viaje]) -> int:
        """Registra un upsert de circulaciones y devuelve cuántas habría procesado."""
        return self._registrar("upsert_circulaciones", viajes)

    def update_delays(self, actualizaciones: Sequence[Actualizacion]) -> int:
        """Registra una actualización de retrasos y devuelve cuántos habría tocado."""
        return self._registrar("update_delays", actualizaciones)

    def reiniciar_ausentes(self, presentes: Collection[str], ahora: datetime) -> int:
        """Registra el reinicio de ausentes; sin base no se sabe cuántos habría tocado."""
        self.operaciones.append(
            {"operation": "reiniciar_ausentes", "count": len(presentes), "sample": None}
        )
        return 0

    def _registrar[T: (Ruta, Viaje, Actualizacion)](
        self, operacion: str, elementos: Sequence[T]
    ) -> int:
        """Añade una operación al registro.

        Args:
            operacion: Nombre de la operación.
            elementos: Elementos que se habrían enviado a la base.

        Returns:
            Número de elementos de la operación.
        """
        self.operaciones.append(
            {
                "operation": operacion,
                "count": len(elementos),
                "sample": elementos[0].model_dump() if elementos else None,
            }
        )
        return len(elementos)

    def resumen(self) -> str:
        """Texto con las operaciones registradas."""
        lineas = ["=== DRY RUN ==="]
        for operacion in self.operaciones:
            lineas.append(f"  {operacion['operation']}: {operacion['count']} registros")
            if operacion.get("sample"):
                lineas.append(f"    Ejemplo: {operacion['sample']}")
        lineas.append("================")
        return "\n".join(lineas)
