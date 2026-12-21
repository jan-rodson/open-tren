"""Tests de SupabaseStorage y DryRunStorage con un cliente falso (sin red)."""

from datetime import UTC, date, datetime, time
from typing import Any

import pytest

from src.models import Actualizacion, Ruta, Viaje
from src.storage import DryRunStorage, SupabaseStorage
from src.storage import supabase_client as modulo
from src.storage.supabase_client import _lotes

# region Fakes


class RespuestaFalsa:
    """Imita la respuesta de supabase-py."""

    def __init__(self, data: Any) -> None:
        self.data = data


class ConsultaFalsa:
    """Imita el constructor de consultas de supabase-py: cada método devuelve `self`."""

    def __init__(self, cliente: "ClienteFalso", primer_paso: tuple[str, Any, dict[str, Any]]):
        self._cliente = cliente
        self._pasos = [primer_paso]

    def __getattr__(self, nombre: str) -> Any:
        if nombre.startswith("__"):
            raise AttributeError(nombre)

        def metodo(*args: Any, **kwargs: Any) -> "ConsultaFalsa":
            self._pasos.append((nombre, args, kwargs))
            return self

        return metodo

    def execute(self) -> RespuestaFalsa:
        self._cliente.llamadas.append(list(self._pasos))
        return RespuestaFalsa(self._cliente.respuesta)


class ClienteFalso:
    """Registra las consultas que le hace el almacenamiento."""

    def __init__(self, respuesta: Any = None) -> None:
        self.respuesta = respuesta
        self.llamadas: list[list[tuple[str, Any, dict[str, Any]]]] = []

    def table(self, nombre: str) -> ConsultaFalsa:
        """Devuelve una consulta sobre la tabla `nombre`."""
        return ConsultaFalsa(self, ("table", nombre, {}))

    def rpc(self, funcion: str, params: dict[str, Any]) -> ConsultaFalsa:
        """Devuelve una llamada a la función `funcion`."""
        return ConsultaFalsa(self, ("rpc", (funcion, params), {}))


def _paso(
    llamada: list[tuple[str, Any, dict[str, Any]]], nombre: str
) -> tuple[str, Any, dict[str, Any]]:
    assert any(paso[0] == nombre for paso in llamada), llamada
    return next(paso for paso in llamada if paso[0] == nombre)


def _viaje(trip_id: str) -> Viaje:
    return Viaje(
        trip_id=trip_id,
        codigo_tren=trip_id[:-11],
        fecha=date(2026, 2, 20),
        route_id="R1",
        hora_salida=time(8, 0),
        hora_llegada=time(10, 0),
        delay_segundos=0,
    )


def _storage(respuesta: Any = None) -> tuple[SupabaseStorage, ClienteFalso]:
    cliente = ClienteFalso(respuesta)
    storage = SupabaseStorage(client=cliente)  # type: ignore[arg-type]
    return storage, cliente


# endregion

# region Constructor


def _create_client_en(llamadas: list[tuple[str, str]], monkeypatch: pytest.MonkeyPatch) -> None:
    """Sustituye create_client por otra que solo apunta los parámetros que recibe."""

    def create_client(url: str, key: str) -> None:
        llamadas.append((url, key))

    monkeypatch.setattr(modulo, "create_client", create_client)


def test_init_sin_variables_lanza_error(monkeypatch: pytest.MonkeyPatch):
    """Given: sin URL ni clave en el entorno. When: se crea el storage. Then: ValueError."""
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)

    with pytest.raises(ValueError, match="SUPABASE_URL y SUPABASE_KEY"):
        SupabaseStorage()


def test_init_con_entorno_llama_create_client(monkeypatch: pytest.MonkeyPatch):
    """Given: URL y clave en el entorno. When: se crea el storage. Then: usa ambas."""
    llamadas: list[tuple[str, str]] = []
    monkeypatch.setenv("SUPABASE_URL", "http://supabase:8000")
    monkeypatch.setenv("SUPABASE_KEY", "clave")
    _create_client_en(llamadas, monkeypatch)

    SupabaseStorage()

    assert llamadas == [("http://supabase:8000", "clave")]


def test_init_parametros_mandan_sobre_entorno(monkeypatch: pytest.MonkeyPatch):
    """Given: variables en el entorno y parámetros. When: se crea. Then: ganan los parámetros."""
    monkeypatch.setenv("SUPABASE_URL", "http://otro")
    llamadas: list[tuple[str, str]] = []
    _create_client_en(llamadas, monkeypatch)

    SupabaseStorage(url="http://parametro", key="k1")

    assert llamadas == [("http://parametro", "k1")]


# endregion

# region Lotes


@pytest.mark.parametrize(
    ("total", "tamano", "esperado"),
    [(0, 3, []), (2, 3, [2]), (3, 3, [3]), (7, 3, [3, 3, 1])],
)
def test_lotes_divide_en_tamanos(total: int, tamano: int, esperado: list[int]):
    """Given: una secuencia. When: se divide en lotes. Then: tamaños consecutivos correctos."""
    assert [len(lote) for lote in _lotes(list(range(total)), tamano)] == esperado


def test_lotes_usa_tamano_por_defecto_del_modulo(monkeypatch: pytest.MonkeyPatch):
    """Given: TAMANO_LOTE=2. When: se divide sin tamaño. Then: lotes de 2."""
    monkeypatch.setattr(modulo, "TAMANO_LOTE", 2)

    assert [len(lote) for lote in _lotes([1, 2, 3])] == [2, 1]


# endregion

# region Escritura


def test_upsert_rutas_envia_campos_y_cuenta_respuesta():
    """Given: dos rutas. When: se hace upsert. Then: se envían y devuelve 2."""
    storage, cliente = _storage(respuesta=[{"route_id": "R1"}, {"route_id": "R2"}])
    rutas = [Ruta(route_id="R1", tipo_servicio="AVE", origen_nombre="A", destino_nombre="B")]

    total = storage.upsert_rutas(rutas)

    assert total == 2
    (llamada,) = cliente.llamadas
    assert _paso(llamada, "table")[1] == "rutas"
    args, kwargs = _paso(llamada, "upsert")[1:]
    assert args == ([rutas[0].model_dump()],)
    assert kwargs == {"on_conflict": "route_id"}


def test_upsert_rutas_divide_en_lotes(monkeypatch: pytest.MonkeyPatch):
    """Given: TAMANO_LOTE=2 y 5 rutas. When: se hace upsert. Then: 3 llamadas."""
    monkeypatch.setattr(modulo, "TAMANO_LOTE", 2)
    storage, cliente = _storage(respuesta=[])
    rutas = [
        Ruta(route_id=f"R{i}", tipo_servicio="AVE", origen_nombre="A", destino_nombre="B")
        for i in range(5)
    ]

    storage.upsert_rutas(rutas)

    assert [len(_paso(llamada, "upsert")[1][0]) for llamada in cliente.llamadas] == [2, 2, 1]


def test_upsert_rutas_vacio_no_llama():
    """Given: ninguna ruta. When: se hace upsert. Then: 0 y sin llamadas."""
    storage, cliente = _storage()

    assert storage.upsert_rutas([]) == 0
    assert cliente.llamadas == []


def test_upsert_circulaciones_payload_sin_retraso():
    """Given: un viaje. When: se hace upsert. Then: se envían los datos estáticos sin delay."""
    storage, cliente = _storage(respuesta=[])
    viaje = _viaje("0019012026-02-20")

    total = storage.upsert_circulaciones([viaje])

    assert total == 0
    (args, _kwargs) = _paso(cliente.llamadas[0], "upsert")[1:]
    assert args[0] == [
        {
            "trip_id": "0019012026-02-20",
            "codigo_tren": "00190",
            "fecha": "2026-02-20",
            "route_id": "R1",
            "hora_salida": "08:00:00",
            "hora_llegada": "10:00:00",
        }
    ]


def test_update_delays_deduplica_y_usa_la_funcion():
    """Given: dos actualizaciones del mismo viaje. When: se actualizan. Then: gana la última."""
    storage, cliente = _storage(respuesta=1)
    actualizaciones = [
        Actualizacion(
            trip_id="0019012026-02-20", delay_segundos=10, schedule_relationship="SCHEDULED"
        ),
        Actualizacion(
            trip_id="0019012026-02-20", delay_segundos=99, schedule_relationship="SCHEDULED"
        ),
    ]

    total = storage.update_delays(actualizaciones)

    assert total == 1
    (llamada,) = cliente.llamadas
    funcion, params = _paso(llamada, "rpc")[1]
    assert funcion == "actualizar_delays"
    assert params == {
        "p_actualizaciones": [
            {"trip_id": "0019012026-02-20", "delay_segundos": 99, "cancelado": False}
        ]
    }


@pytest.mark.parametrize("cancelacion_primero", [True, False])
def test_update_delays_la_cancelacion_gana(cancelacion_primero: bool):
    """Given: retraso y cancelación del mismo viaje. When: se actualiza. Then: queda cancelado."""
    storage, cliente = _storage(respuesta=1)
    actualizaciones = [
        Actualizacion(trip_id="t", delay_segundos=0, schedule_relationship="CANCELED"),
        Actualizacion(trip_id="t", delay_segundos=600, schedule_relationship="SCHEDULED"),
    ]

    storage.update_delays(actualizaciones if cancelacion_primero else actualizaciones[::-1])

    _funcion, params = _paso(cliente.llamadas[0], "rpc")[1]
    assert params["p_actualizaciones"] == [{"trip_id": "t", "delay_segundos": 0, "cancelado": True}]


def test_update_delays_respuesta_none_cuenta_cero():
    """Given: la función devuelve null. When: se actualizan. Then: cuenta 0."""
    storage, _cliente = _storage(respuesta=None)

    assert (
        storage.update_delays(
            [Actualizacion(trip_id="t", delay_segundos=1, schedule_relationship="SCHEDULED")]
        )
        == 0
    )


def test_update_delays_vacio_no_llama():
    """Given: sin actualizaciones. When: se actualizan. Then: 0 y sin llamadas."""
    storage, cliente = _storage()

    assert storage.update_delays([]) == 0
    assert cliente.llamadas == []


def test_reiniciar_ausentes_envia_todo_en_una_llamada(monkeypatch: pytest.MonkeyPatch):
    """Given: más viajes que TAMANO_LOTE. When: se reinicia. Then: una sola llamada con todos."""
    monkeypatch.setattr(modulo, "TAMANO_LOTE", 1)
    storage, cliente = _storage(respuesta=4)

    total = storage.reiniciar_ausentes({"b", "a"}, datetime(2026, 2, 20, 12, 0, tzinfo=UTC))

    assert total == 4
    (llamada,) = cliente.llamadas
    assert _paso(llamada, "rpc")[1] == (
        "reiniciar_delays_ausentes",
        {"p_presentes": ["a", "b"], "p_ahora": "2026-02-20T12:00:00+00:00"},
    )


# endregion

# region Lectura


def test_obtener_por_filtros_filtra_por_ruta_con_inner_join():
    """Given: filtros de fecha y ruta. When: se consulta. Then: inner join y filtros en rutas."""
    filas = [{"trip_id": "t", "rutas": {"route_id": "R1"}}]
    storage, cliente = _storage(respuesta=filas)

    resultado = storage.obtener_por_filtros(
        "2026-02-01", "2026-02-28", tipo_servicio="AVE", origen="Madrid", destino="Sevilla"
    )

    assert resultado == filas
    (llamada,) = cliente.llamadas
    assert _paso(llamada, "select")[1] == ("*, rutas!inner(*)",)
    assert _paso(llamada, "gte")[1] == ("fecha", "2026-02-01")
    assert _paso(llamada, "lte")[1] == ("fecha", "2026-02-28")
    assert _paso(llamada, "eq")[1] == ("rutas.tipo_servicio", "AVE")
    assert _paso(llamada, "ilike")[1] == ("rutas.origen_nombre", "%Madrid%")
    assert [paso[1] for paso in llamada if paso[0] == "ilike"] == [
        ("rutas.origen_nombre", "%Madrid%"),
        ("rutas.destino_nombre", "%Sevilla%"),
    ]
    assert _paso(llamada, "range")[1] == (0, 99)


def test_obtener_por_filtros_sin_filtros_de_ruta():
    """Given: solo fechas. When: se consulta. Then: no hay eq ni ilike."""
    storage, cliente = _storage(respuesta=[])

    storage.obtener_por_filtros("2026-02-01", "2026-02-28", limite=10, offset=20)

    nombres = [paso[0] for paso in cliente.llamadas[0]]
    assert "eq" not in nombres
    assert "ilike" not in nombres
    assert _paso(cliente.llamadas[0], "range")[1] == (20, 29)


# endregion

# region Dry-run


def test_dry_run_registra_operaciones_y_cuenta():
    """Given: un DryRunStorage. When: se escriben elementos. Then: los cuenta sin red."""
    storage = DryRunStorage()
    viaje = _viaje("0019012026-02-20")

    assert storage.upsert_circulaciones([viaje]) == 1
    assert storage.update_delays([]) == 0

    assert [op["operation"] for op in storage.operaciones] == [
        "upsert_circulaciones",
        "update_delays",
    ]
    assert storage.operaciones[0]["sample"] == viaje.model_dump()


def test_dry_run_resumen_lista_operaciones():
    """Given: operaciones registradas. When: se pide el resumen. Then: salen con su conteo."""
    storage = DryRunStorage()
    storage.upsert_rutas(
        [Ruta(route_id="R1", tipo_servicio="AVE", origen_nombre="A", destino_nombre="B")]
    )

    resumen = storage.resumen()

    assert "upsert_rutas: 1 registros" in resumen
    assert "R1" in resumen
