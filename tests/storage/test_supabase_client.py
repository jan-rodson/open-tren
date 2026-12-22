"""Tests de SupabaseStorage y DryRunStorage con un cliente falso (sin red)."""

from datetime import UTC, date, datetime, time
from typing import Any

import pytest

from src.models import Actualizacion, Horario, Parada, Posicion, Ruta, Viaje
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


#: Instante de las capturas de prueba.
AHORA = datetime(2026, 2, 20, 12, 0, tzinfo=UTC)


def _viaje(trip_id: str, fecha: date = date(2026, 2, 20)) -> Viaje:
    return Viaje(
        trip_id=trip_id,
        codigo_tren=trip_id[:-10],
        fecha=fecha,
        route_id="R1",
        hora_salida=time(8, 0),
        hora_llegada=time(10, 0),
        delay_segundos=0,
        horarios=(Horario(orden=1, parada_id="17000", llegada=28800, salida=28800),),
    )


def _actualizacion(
    trip_id: str, delay: int = 0, estado: str = "SCHEDULED", parada: str | None = None
) -> Actualizacion:
    return Actualizacion(
        trip_id=trip_id, delay_segundos=delay, schedule_relationship=estado, proxima_parada=parada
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


def test_upsert_paradas_envia_campos():
    """Given: una estación. When: se hace upsert. Then: va a `paradas` por su identificador."""
    storage, cliente = _storage(respuesta=[{}])
    parada = Parada(parada_id="17000", nombre="Chamartín", latitud=40.4, longitud=-3.6)

    assert storage.upsert_paradas([parada]) == 1

    (llamada,) = cliente.llamadas
    assert _paso(llamada, "table")[1] == "paradas"
    assert _paso(llamada, "upsert")[1:] == (
        ([parada.model_dump()],),
        {"on_conflict": "parada_id"},
    )


def test_cargar_circulaciones_una_llamada_por_dia():
    """Given: viajes de dos días desordenados. When: se cargan. Then: un día por llamada."""
    storage, cliente = _storage(respuesta=2)
    viajes = [
        _viaje("0019012026-02-20", date(2026, 2, 21)),
        _viaje("0019012026-02-20"),
        _viaje("0020012026-02-19", date(2026, 2, 21)),
    ]

    assert storage.cargar_circulaciones(viajes) == 4

    llamadas = [_paso(llamada, "rpc")[1] for llamada in cliente.llamadas]
    assert [(f, p["p_fecha"]) for f, p in llamadas] == [
        ("cargar_dia", "2026-02-20"),
        ("cargar_dia", "2026-02-21"),
    ]
    assert [c["codigo_tren"] for c in llamadas[1][1]["p_circulaciones"]] == ["001901", "002001"]


def test_cargar_circulaciones_payload_sin_retraso():
    """Given: un viaje. When: se carga. Then: datos estáticos y paradas, sin el retraso."""
    storage, cliente = _storage(respuesta=1)

    storage.cargar_circulaciones([_viaje("0019012026-02-19")])

    _funcion, params = _paso(cliente.llamadas[0], "rpc")[1]
    assert params == {
        "p_fecha": "2026-02-20",
        "p_circulaciones": [
            {
                "codigo_tren": "001901",
                "trip_id": "0019012026-02-19",
                "route_id": "R1",
                "hora_salida": "08:00:00",
                "hora_llegada": "10:00:00",
            }
        ],
        "p_horarios": [
            {
                "codigo_tren": "001901",
                "orden": 1,
                "parada_id": "17000",
                "llegada": 28800,
                "salida": 28800,
            }
        ],
    }


def test_cargar_circulaciones_vacio_no_llama():
    """Given: ningún viaje. When: se cargan. Then: 0 y no se borra ningún día."""
    storage, cliente = _storage()

    assert storage.cargar_circulaciones([]) == 0
    assert cliente.llamadas == []


def test_update_delays_envia_codigo_parada_e_instante():
    """Given: un retraso y una cancelación. When: se actualizan. Then: una llamada con los dos."""
    storage, cliente = _storage(respuesta=2)
    actualizaciones = [
        _actualizacion("0019012026-02-19", 99, parada="17000"),
        _actualizacion("0020012026-02-20", estado="CANCELED"),
    ]

    assert storage.update_delays(actualizaciones, AHORA) == 2

    (llamada,) = cliente.llamadas
    assert _paso(llamada, "rpc")[1] == (
        "actualizar_delays",
        {
            "p_actualizaciones": [
                {
                    "codigo_tren": "001901",
                    "delay_segundos": 99,
                    "cancelado": False,
                    "proxima_parada": "17000",
                },
                {
                    "codigo_tren": "002001",
                    "delay_segundos": 0,
                    "cancelado": True,
                    "proxima_parada": None,
                },
            ],
            "p_ahora": "2026-02-20T12:00:00+00:00",
        },
    )


def test_update_delays_respuesta_none_cuenta_cero():
    """Given: la función devuelve null. When: se actualizan. Then: cuenta 0."""
    storage, _cliente = _storage(respuesta=None)

    assert storage.update_delays([_actualizacion("0019012026-02-19")], AHORA) == 0


@pytest.mark.parametrize("trip_ids", [[], ["SPECIAL_9791920261222"]])
def test_update_delays_sin_trenes_del_gtfs_no_llama(trip_ids: list[str]):
    """Given: nada, o solo trenes especiales. When: se actualizan. Then: 0 y sin llamadas."""
    storage, cliente = _storage()

    assert storage.update_delays([_actualizacion(t) for t in trip_ids], AHORA) == 0
    assert cliente.llamadas == []


def test_reiniciar_ausentes_envia_todo_en_una_llamada(monkeypatch: pytest.MonkeyPatch):
    """Given: más viajes que TAMANO_LOTE. When: se reinicia. Then: una sola llamada con todos."""
    monkeypatch.setattr(modulo, "TAMANO_LOTE", 1)
    storage, cliente = _storage(respuesta=4)

    total = storage.reiniciar_ausentes({"b2026-02-20", "a2026-02-19", "SPECIAL_1"}, AHORA)

    assert total == 4
    (llamada,) = cliente.llamadas
    assert _paso(llamada, "rpc")[1] == (
        "reiniciar_delays_ausentes",
        {"p_presentes": ["a", "b"], "p_ahora": "2026-02-20T12:00:00+00:00"},
    )


def test_calcular_retrasos_llama_a_la_funcion():
    """Given: un día. When: se resume. Then: llama a la función con la fecha."""
    storage, cliente = _storage(respuesta=7)

    assert storage.calcular_retrasos(date(2026, 2, 20)) == 7

    (llamada,) = cliente.llamadas
    assert _paso(llamada, "rpc")[1] == ("calcular_retrasos", {"p_fecha": "2026-02-20"})


def test_reiniciar_ausentes_sin_codigos_no_llama():
    """Given: ningún trip_id reconocible. When: se reinicia. Then: no se tocan los retrasos."""
    storage, cliente = _storage()

    assert storage.reiniciar_ausentes({"SPECIAL_1"}, AHORA) == 0
    assert cliente.llamadas == []


def test_actualizar_posiciones_envia_codigo_en_vez_de_trip_id():
    """Given: un tren y uno especial. When: se actualizan. Then: solo va el del GTFS."""
    storage, cliente = _storage(respuesta=1)
    posiciones = [
        Posicion(vehiculo_id="00190", trip_id="0019012026-02-19", latitud=40.0, longitud=-3.0),
        Posicion(vehiculo_id="97919", trip_id="SPECIAL_979", latitud=41.0, longitud=-3.0),
    ]

    assert storage.actualizar_posiciones(posiciones, AHORA) == 1

    funcion, params = _paso(cliente.llamadas[0], "rpc")[1]
    assert funcion == "actualizar_posiciones"
    assert params["p_posiciones"] == [
        {
            "vehiculo_id": "00190",
            "latitud": 40.0,
            "longitud": -3.0,
            "estado": None,
            "parada_id": None,
            "codigo_tren": "001901",
        }
    ]


def test_actualizar_posiciones_vacio_borra_las_anteriores():
    """Given: un feed sin trenes. When: se actualiza. Then: se envía la lista vacía."""
    storage, cliente = _storage(respuesta=0)

    assert storage.actualizar_posiciones([], AHORA) == 0
    assert len(cliente.llamadas) == 1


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
    assert _paso(llamada, "is_")[1] == ("principal", "null")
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

    assert storage.cargar_circulaciones([viaje]) == 1
    assert storage.update_delays([], AHORA) == 0

    assert [op["operation"] for op in storage.operaciones] == [
        "cargar_circulaciones",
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
