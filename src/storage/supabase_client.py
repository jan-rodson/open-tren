"""Cliente de almacenamiento en Supabase.

Escribe y lee las tablas definidas en `supabase/migrations`.
"""

import logging
import os
from collections.abc import Collection, Iterator, Sequence
from datetime import date, datetime
from itertools import groupby
from typing import Any, Protocol, cast

from pydantic import BaseModel

from src.models import Actualizacion, Parada, Posicion, Ruta, Viaje
from src.processors.trip_id import extraer_codigo
from supabase import Client, create_client

logger = logging.getLogger(__name__)

TAMANO_LOTE = 1000


class Almacenamiento(Protocol):
    """Operaciones de persistencia que necesita el pipeline."""

    def upsert_rutas(self, rutas: Sequence[Ruta]) -> int: ...

    def upsert_paradas(self, paradas: Sequence[Parada]) -> int: ...

    def cargar_circulaciones(self, viajes: Sequence[Viaje]) -> int: ...

    def update_delays(self, actualizaciones: Sequence[Actualizacion], ahora: datetime) -> int: ...

    def reiniciar_ausentes(self, presentes: Collection[str], ahora: datetime) -> int: ...

    def actualizar_posiciones(self, posiciones: Sequence[Posicion], ahora: datetime) -> int: ...

    def calcular_retrasos(self, fecha: date) -> int: ...


def _lotes[T](elementos: Sequence[T], tamano: int | None = None) -> Iterator[Sequence[T]]:
    """Divide una secuencia en lotes de `tamano` elementos (por defecto, `TAMANO_LOTE`)."""
    tamano = TAMANO_LOTE if tamano is None else tamano
    for inicio in range(0, len(elementos), tamano):
        yield elementos[inicio : inicio + tamano]


def _codigo(trip_id: str) -> str | None:
    """Código de tren de un `trip_id` del feed, o `None` si no tiene el formato de Renfe."""
    try:
        return extraer_codigo(trip_id)
    except ValueError:
        # Los trenes especiales (`SPECIAL_…`) no están en el GTFS: llegan en cada captura.
        logger.debug("trip_id ignorado: '%s'", trip_id)
        return None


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
        return self._upsert("rutas", rutas, "route_id")

    def upsert_paradas(self, paradas: Sequence[Parada]) -> int:
        """Inserta o actualiza estaciones por `parada_id`.

        Returns:
            Número de paradas procesadas.
        """
        return self._upsert("paradas", paradas, "parada_id")

    def _upsert(self, tabla: str, filas: Sequence[BaseModel], clave: str) -> int:
        """Inserta o actualiza `filas` por lotes y devuelve cuántas se han procesado."""
        total = 0
        for lote in _lotes(filas):
            datos = [fila.model_dump() for fila in lote]
            # supabase-py no da un tipo completo a `upsert` ni a su resultado.
            consulta = cast(Any, self.client.table(tabla)).upsert(datos, on_conflict=clave)
            total += len(consulta.execute().data or [])
        return total

    def cargar_circulaciones(self, viajes: Sequence[Viaje]) -> int:
        """Sustituye la programación de cada día que aparece en `viajes`.

        Llama una vez por día a la función `cargar_dia` de la base, que carga circulaciones y
        paradas en la misma transacción. Las que ya existían conservan el retraso recibido del
        tiempo real; las que el GTFS ya no incluye se borran si no se han visto en el feed.

        Args:
            viajes: Todas las circulaciones de los días que se quieren cargar.

        Returns:
            Número de circulaciones procesadas.
        """

        def dia(viaje: Viaje) -> date:
            return viaje.fecha

        total = 0
        for fecha, grupo in groupby(sorted(viajes, key=dia), key=dia):
            del_dia = list(grupo)
            parametros = {
                "p_fecha": fecha.isoformat(),
                "p_circulaciones": [
                    {
                        "codigo_tren": v.codigo_tren,
                        "trip_id": v.trip_id,
                        "route_id": v.route_id,
                        "hora_salida": v.hora_salida.isoformat(),
                        "hora_llegada": v.hora_llegada.isoformat(),
                    }
                    for v in del_dia
                ],
                "p_horarios": [
                    {"codigo_tren": v.codigo_tren, **h.model_dump()}
                    for v in del_dia
                    for h in v.horarios
                ],
            }
            resultado = self.client.rpc("cargar_dia", parametros).execute()
            total += cast(int | None, resultado.data) or 0
        return total

    def update_delays(self, actualizaciones: Sequence[Actualizacion], ahora: datetime) -> int:
        """Actualiza el retraso y la cancelación de las circulaciones y guarda el histórico.

        Llama a la función `actualizar_delays` de la base, que decide a qué día de servicio
        corresponde cada tren, solo toca circulaciones que ya existen y no reescribe las que no
        cambian. Va todo en una llamada: si el feed trae a la vez el retraso y la cancelación de
        un tren, la función tiene que ver ambos.

        Args:
            actualizaciones: Actualizaciones del feed, en su orden.
            ahora: Instante de la captura, con zona horaria.

        Returns:
            Número de circulaciones modificadas.
        """
        elementos = [
            {
                "codigo_tren": codigo,
                "delay_segundos": a.delay_segundos,
                "cancelado": a.cancelado,
                "proxima_parada": a.proxima_parada,
            }
            for a in actualizaciones
            if (codigo := _codigo(a.trip_id))
        ]
        if not elementos:
            return 0

        parametros = {"p_actualizaciones": elementos, "p_ahora": ahora.isoformat()}
        resultado = self.client.rpc("actualizar_delays", parametros).execute()
        return cast(int | None, resultado.data) or 0

    def reiniciar_ausentes(self, presentes: Collection[str], ahora: datetime) -> int:
        """Pone a cero el retraso de los viajes que siguen sin aparecer en el feed.

        Llama a la función `reiniciar_delays_ausentes` de la base. La primera ausencia tiene
        que ocurrir antes de la llegada programada y solo se anota; quien falta por primera
        vez después conserva su último retraso.

        Args:
            presentes: `trip_id` de todos los viajes del feed.
            ahora: Instante de la captura, con zona horaria.

        Returns:
            Número de retrasos puestos a cero.
        """
        codigos = {codigo for trip_id in presentes if (codigo := _codigo(trip_id))}
        if not codigos:
            return 0

        # Una sola llamada: por lotes, cada uno vería como ausentes los viajes de los demás.
        parametros = {"p_presentes": sorted(codigos), "p_ahora": ahora.isoformat()}
        resultado = self.client.rpc("reiniciar_delays_ausentes", parametros).execute()
        return cast(int | None, resultado.data) or 0

    def actualizar_posiciones(self, posiciones: Sequence[Posicion], ahora: datetime) -> int:
        """Sustituye las posiciones de los trenes por las de esta captura.

        Llama a la función `actualizar_posiciones` de la base, que deja una fila por vehículo
        y borra los que ya no aparecen.

        Args:
            posiciones: Posiciones del feed. Un vehículo puede venir con varios viajes.
            ahora: Instante de la captura, con zona horaria.

        Returns:
            Número de vehículos en circulación.
        """
        elementos = [
            {**p.model_dump(exclude={"trip_id"}), "codigo_tren": codigo}
            for p in posiciones
            if (codigo := _codigo(p.trip_id))
        ]
        parametros = {"p_posiciones": elementos, "p_ahora": ahora.isoformat()}
        resultado = self.client.rpc("actualizar_posiciones", parametros).execute()
        return cast(int | None, resultado.data) or 0

    def calcular_retrasos(self, fecha: date) -> int:
        """Recalcula el retraso con el que cada tren de un día llegó a cada parada.

        De ahí salen las líneas del mapa y las búsquedas entre dos paradas.

        Args:
            fecha: Día de servicio.

        Returns:
            Número de paradas cuyo retraso ha cambiado.
        """
        parametros = {"p_fecha": fecha.isoformat()}
        resultado = self.client.rpc("calcular_retrasos", parametros).execute()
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
            # Los demás números de un tren no son otro tren.
            .is_("principal", "null")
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

    def upsert_paradas(self, paradas: Sequence[Parada]) -> int:
        """Registra un upsert de paradas y devuelve cuántas habría procesado."""
        return self._registrar("upsert_paradas", paradas)

    def cargar_circulaciones(self, viajes: Sequence[Viaje]) -> int:
        """Registra una carga de circulaciones y devuelve cuántas habría procesado."""
        return self._registrar("cargar_circulaciones", viajes)

    def update_delays(self, actualizaciones: Sequence[Actualizacion], ahora: datetime) -> int:
        """Registra una actualización de retrasos y devuelve cuántos habría tocado."""
        return self._registrar("update_delays", actualizaciones)

    def reiniciar_ausentes(self, presentes: Collection[str], ahora: datetime) -> int:
        """Registra el reinicio de ausentes; sin base no se sabe cuántos habría tocado."""
        self.operaciones.append(
            {"operation": "reiniciar_ausentes", "count": len(presentes), "sample": None}
        )
        return 0

    def actualizar_posiciones(self, posiciones: Sequence[Posicion], ahora: datetime) -> int:
        """Registra una actualización de posiciones y devuelve cuántas habría enviado."""
        return self._registrar("actualizar_posiciones", posiciones)

    def calcular_retrasos(self, fecha: date) -> int:
        """Registra el cálculo de un día; sin base no se sabe cuántas paradas cambiarían."""
        self.operaciones.append(
            {"operation": "calcular_retrasos", "count": 0, "sample": {"fecha": fecha}}
        )
        return 0

    def _registrar(self, operacion: str, elementos: Sequence[BaseModel]) -> int:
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
