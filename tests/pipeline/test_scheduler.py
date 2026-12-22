"""Tests del programador de capturas."""

import asyncio
import zipfile
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from src.config import AVISOS_URL, GTFS_RT_URL, GTFS_STATIC_URL, POSICIONES_URL
from src.pipeline import scheduler as modulo
from src.pipeline.tiempo_real import ResultadoTiempoReal
from src.storage import DryRunStorage

T0 = datetime(2026, 2, 20, 10, 0, tzinfo=UTC)  # 11:00 en Madrid (invierno)
MADRID = modulo.ZONA_HORARIA


class RelojFalso:
    """Reloj que solo avanza cuando el programador duerme."""

    def __init__(self, ahora: datetime) -> None:
        self.ahora = ahora

    def __call__(self) -> datetime:
        return self.ahora

    def avanzar(self, segundos: float) -> None:
        self.ahora += timedelta(seconds=max(segundos, 0))


def _tarea(
    nombre: str,
    registro: list[str],
    intervalo: timedelta,
    proxima: datetime,
    *,
    falla: bool = False,
    al_ejecutar: Callable[[], None] | None = None,
) -> modulo.TareaPeriodica:
    """Crea una tarea que apunta su nombre en `registro` al ejecutarse."""

    async def funcion() -> None:
        registro.append(nombre)
        if al_ejecutar:
            al_ejecutar()
        if falla:
            raise RuntimeError("fallo de prueba")

    return modulo.TareaPeriodica(nombre, funcion, intervalo, proxima)


def _programador(
    tareas: list[modulo.Tarea], reloj: RelojFalso
) -> tuple[modulo.Programador, Callable[[float, asyncio.Event], Awaitable[None]]]:
    async def dormir(segundos: float, _parada: asyncio.Event) -> None:
        reloj.avanzar(segundos)

    return modulo.Programador(tareas, reloj=reloj, dormir=dormir), dormir


# region Configuracion


def test_configuracion_por_defecto_con_entorno_vacio():
    """Given: ninguna variable. When: se lee la configuración. Then: los valores por defecto."""
    config = modulo.Configuracion.desde_entorno({})

    assert config.intervalo_tiempo_real == timedelta(seconds=60)
    assert config.intervalo_snapshot == timedelta(minutes=15)
    assert config.intervalo_posiciones == timedelta(seconds=30)
    assert config.intervalo_avisos == timedelta(minutes=60)
    assert config.hora_gtfs == time(3, 20)
    assert config.gtfs_dias_futuros == 7
    assert config.ejecutar_al_arrancar is False


def test_configuracion_lee_las_variables():
    """Given: variables definidas. When: se lee la configuración. Then: usa sus valores."""
    config = modulo.Configuracion.desde_entorno(
        {
            "INTERVALO_TIEMPO_REAL_SEGUNDOS": "90",
            "INTERVALO_SNAPSHOT_MINUTOS": "5",
            "INTERVALO_POSICIONES_SEGUNDOS": "15",
            "INTERVALO_AVISOS_MINUTOS": "120",
            "GTFS_HORA": "04:05",
            "GTFS_DIAS_FUTUROS": "3",
            "EJECUTAR_AL_ARRANCAR": "true",
        }
    )

    assert config.intervalo_tiempo_real == timedelta(seconds=90)
    assert config.intervalo_snapshot == timedelta(minutes=5)
    assert config.intervalo_posiciones == timedelta(seconds=15)
    assert config.intervalo_avisos == timedelta(minutes=120)
    assert config.hora_gtfs == time(4, 5)
    assert config.gtfs_dias_futuros == 3
    assert config.ejecutar_al_arrancar is True


@pytest.mark.parametrize(
    ("variable", "valor"),
    [
        ("INTERVALO_TIEMPO_REAL_SEGUNDOS", "abc"),
        ("INTERVALO_TIEMPO_REAL_SEGUNDOS", "14"),
        ("INTERVALO_POSICIONES_SEGUNDOS", "1"),
        ("INTERVALO_SNAPSHOT_MINUTOS", "0"),
        ("INTERVALO_AVISOS_MINUTOS", "-5"),
        ("GTFS_HORA", "25:00"),
        ("GTFS_HORA", "tarde"),
        ("GTFS_HORA", "3"),
    ],
)
def test_configuracion_valor_invalido_lanza_error(variable: str, valor: str):
    """Given: una variable con un valor incorrecto. When: se lee. Then: ValueError."""
    with pytest.raises(ValueError, match=variable):
        modulo.Configuracion.desde_entorno({variable: valor})


def test_configuracion_valor_vacio_usa_el_defecto():
    """Given: variables vacías. When: se lee. Then: valores por defecto."""
    config = modulo.Configuracion.desde_entorno(
        {"INTERVALO_TIEMPO_REAL_SEGUNDOS": "  ", "GTFS_HORA": ""}
    )

    assert config.intervalo_tiempo_real == timedelta(seconds=60)
    assert config.hora_gtfs == time(3, 20)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [("true", True), ("1", True), ("SÍ", True), ("yes", True), ("no", False), ("", False)],
)
def test_ejecutar_al_arrancar_detecta_valores_verdaderos(valor: str, esperado: bool):
    """Given: distintos textos. When: se interpreta el booleano. Then: el valor correcto."""
    config = modulo.Configuracion.desde_entorno({"EJECUTAR_AL_ARRANCAR": valor})

    assert config.ejecutar_al_arrancar is esperado


# endregion

# region proxima_hora_diaria


def test_proxima_hora_diaria_hoy_si_todavia_no_ha_llegado():
    """Given: las 11:00 y la hora objetivo es 15:00. When: se calcula. Then: hoy a las 15:00."""
    proxima = modulo.proxima_hora_diaria(T0, time(15, 0))

    assert proxima == datetime(2026, 2, 20, 14, 0, tzinfo=UTC)  # 15:00 Madrid
    assert proxima.tzinfo == UTC


def test_proxima_hora_diaria_maniana_si_ya_ha_pasado():
    """Given: las 11:00 y la hora objetivo es 03:20. When: se calcula. Then: mañana."""
    proxima = modulo.proxima_hora_diaria(T0, time(3, 20))

    assert proxima == datetime(2026, 2, 21, 2, 20, tzinfo=UTC)
    assert proxima.astimezone(MADRID).time() == time(3, 20)


def test_proxima_hora_diaria_respeta_el_cambio_de_horario():
    """Given: el día del cambio a horario de verano. When: se calcula. Then: la hora local manda."""
    ahora = datetime(2026, 3, 28, 23, 0, tzinfo=UTC)  # 00:00 del 29 de marzo en Madrid

    proxima = modulo.proxima_hora_diaria(ahora, time(3, 30))

    # A las 02:00 los relojes saltan a las 03:00: las 03:30 son las 01:30 UTC.
    assert proxima == datetime(2026, 3, 29, 1, 30, tzinfo=UTC)


def test_tarea_periodica_y_diaria_calculan_la_siguiente():
    """Given: las dos clases de tarea. When: calculan su siguiente ejecución. Then: correcta."""

    async def nada() -> None:
        return None

    periodica = modulo.TareaPeriodica("p", nada, timedelta(minutes=5), T0)
    diaria = modulo.TareaDiaria("d", nada, time(3, 20), T0)

    assert periodica.siguiente(T0) == T0 + timedelta(minutes=5)
    assert diaria.siguiente(T0) == datetime(2026, 2, 21, 2, 20, tzinfo=UTC)


# endregion

# region Programador


@pytest.mark.asyncio
async def test_programador_ejecuta_en_orden_y_repite():
    """Given: dos tareas periódicas. When: pasa el tiempo. Then: cada una corre cuando toca."""
    reloj = RelojFalso(T0)
    registro: list[str] = []
    parada = asyncio.Event()
    tareas: list[modulo.Tarea] = [
        _tarea(
            "lenta",
            registro,
            timedelta(minutes=10),
            T0,
            al_ejecutar=lambda: parada.set() if registro.count("lenta") == 2 else None,
        ),
        _tarea("rapida", registro, timedelta(minutes=5), T0 + timedelta(minutes=1)),
    ]
    programador, _ = _programador(tareas, reloj)

    await programador.ejecutar(parada)

    assert registro == ["lenta", "rapida", "rapida", "lenta"]
    assert tareas[1].proxima == T0 + timedelta(minutes=11)
    assert reloj.ahora == T0 + timedelta(minutes=10)


@pytest.mark.asyncio
async def test_programador_una_tarea_que_falla_no_detiene_al_resto():
    """Given: una tarea que lanza excepción. When: le toca. Then: se registra y siguen las demás."""
    reloj = RelojFalso(T0)
    registro: list[str] = []
    parada = asyncio.Event()
    tareas: list[modulo.Tarea] = [
        _tarea("rota", registro, timedelta(minutes=5), T0, falla=True),
        _tarea("sana", registro, timedelta(minutes=5), T0, al_ejecutar=lambda: parada.set()),
    ]
    programador, _ = _programador(tareas, reloj)

    await programador.ejecutar(parada)

    assert registro == ["rota", "sana"]
    assert tareas[0].proxima == T0 + timedelta(minutes=5)


@pytest.mark.asyncio
async def test_programador_se_detiene_con_el_evento_de_parada():
    """Given: se pide parar mientras se espera. When: llega el momento. Then: no ejecuta más."""
    reloj = RelojFalso(T0)
    registro: list[str] = []
    parada = asyncio.Event()
    tareas: list[modulo.Tarea] = [
        _tarea("a", registro, timedelta(minutes=5), T0 + timedelta(minutes=5))
    ]

    async def dormir(segundos: float, _parada: asyncio.Event) -> None:
        reloj.avanzar(segundos)
        parada.set()  # llega SIGTERM durante la espera

    programador = modulo.Programador(tareas, reloj=reloj, dormir=dormir)

    await programador.ejecutar(parada)

    assert registro == []


def test_programador_sin_tareas_lanza_error():
    """Given: ninguna tarea. When: se crea el programador. Then: ValueError."""
    with pytest.raises(ValueError, match="al menos una tarea"):
        modulo.Programador([])


@pytest.mark.asyncio
async def test_dormir_o_parar_termina_antes_con_la_parada():
    """Given: una espera larga. When: se activa la parada. Then: termina enseguida."""
    parada = asyncio.Event()
    asyncio.get_running_loop().call_later(0.01, parada.set)

    await asyncio.wait_for(modulo.dormir_o_parar(60, parada), timeout=2)


@pytest.mark.asyncio
async def test_dormir_o_parar_espera_el_plazo_sin_parada():
    """Given: una espera corta. When: nadie para. Then: termina al cabo del plazo."""
    await modulo.dormir_o_parar(0.01, asyncio.Event())


# endregion

# region construir_tareas


def _nombres(tareas: list[modulo.Tarea]) -> dict[str, datetime]:
    return {t.nombre: t.proxima for t in tareas}


def test_construir_tareas_con_storage_crea_todas():
    """Given: configuración por defecto y storage. When: se construyen. Then: 5 tareas programadas."""
    config = modulo.Configuracion()

    tareas = modulo.construir_tareas(config, DryRunStorage(), T0)

    proximas = _nombres(tareas)
    assert proximas == {
        "tiempo_real": T0 + timedelta(seconds=60),
        "posiciones": T0 + timedelta(seconds=30),
        "avisos": T0 + timedelta(minutes=60),
        "retrasos": T0 + timedelta(minutes=5),
        "gtfs": datetime(2026, 2, 21, 2, 20, tzinfo=UTC),
    }


def test_construir_tareas_sin_storage_omite_el_gtfs():
    """Given: storage None (dry-run). When: se construyen. Then: todo menos el GTFS."""
    nombres = list(_nombres(modulo.construir_tareas(modulo.Configuracion(), None, T0)))

    assert nombres == ["tiempo_real", "posiciones", "avisos"]


def test_construir_tareas_recupera_huecos_solo_con_repositorio():
    """Given: un repositorio de capturas. When: se crean las tareas. Then: hay recuperación."""
    config = modulo.Configuracion.desde_entorno({"CAPTURAS_REPO": "o/r"})

    con_repo = _nombres(modulo.construir_tareas(config, DryRunStorage(), T0))
    sin_repo = _nombres(modulo.construir_tareas(modulo.Configuracion(), DryRunStorage(), T0))

    assert "recuperacion" in con_repo
    assert "recuperacion" not in sin_repo


def test_construir_tareas_ejecutar_al_arrancar_programa_todo_para_ahora():
    """Given: EJECUTAR_AL_ARRANCAR. When: se construyen. Then: todas empiezan ya."""
    config = modulo.Configuracion(ejecutar_al_arrancar=True)

    assert set(_nombres(modulo.construir_tareas(config, DryRunStorage(), T0)).values()) == {T0}


@pytest.mark.asyncio
async def test_las_tareas_ejecutan_contra_la_api(
    tmp_path: Path, gtfs_static_files: Path, monkeypatch: pytest.MonkeyPatch
):
    """Given: todas las tareas y la API simulada. When: se ejecutan. Then: escriben sin errores."""
    monkeypatch.setattr("src.pipeline.tiempo_real.RAW_DATA_DIR", tmp_path)
    monkeypatch.setattr("src.pipeline.avisos.RAW_DATA_DIR", tmp_path)
    monkeypatch.setattr("src.pipeline.gtfs_estatico.GTFS_DIR", tmp_path)

    zip_path = tmp_path / "feed.zip"
    with zipfile.ZipFile(zip_path, "w") as zip_ref:
        for fichero in gtfs_static_files.glob("*.txt"):
            zip_ref.write(fichero, fichero.name)
    feed_rt: dict[str, Any] = {
        "entity": [{"tripUpdate": {"trip": {"tripId": "0019012026-02-20"}, "delay": 30}}]
    }

    storage = DryRunStorage()
    tareas = modulo.construir_tareas(modulo.Configuracion(ejecutar_al_arrancar=True), storage, T0)

    with respx.mock:
        respx.get(GTFS_RT_URL).mock(return_value=httpx.Response(200, json=feed_rt))
        respx.get(POSICIONES_URL).mock(return_value=httpx.Response(200, json={"entity": []}))
        respx.get(AVISOS_URL).mock(return_value=httpx.Response(200, json=[]))
        respx.get(GTFS_STATIC_URL).mock(
            return_value=httpx.Response(200, content=zip_path.read_bytes())
        )

        # Mismo criterio que el programador: a igual hora, manda el orden de la lista.
        for tarea in sorted(tareas, key=lambda t: t.proxima):
            await tarea.funcion()

    # Los viajes se cargan antes que los retrasos: si no, la primera captura no toca nada.
    assert [op["operation"] for op in storage.operaciones] == [
        "upsert_rutas",
        "upsert_paradas",
        "cargar_circulaciones",
        "update_delays",
        "reiniciar_ausentes",
        "actualizar_posiciones",
        "calcular_retrasos",
        "calcular_retrasos",
    ]


@pytest.mark.asyncio
async def test_tiempo_real_guarda_el_snapshot_cada_cierto_tiempo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Given: una captura por minuto. When: se repite antes de tiempo. Then: un solo snapshot."""
    guardados: list[bool] = []

    async def capturar(_storage: object, *, guardar_snapshot: bool) -> ResultadoTiempoReal:
        guardados.append(guardar_snapshot)
        return ResultadoTiempoReal(T0, tmp_path if guardar_snapshot else None, 0, 0)

    monkeypatch.setattr(modulo, "capturar_tiempo_real", capturar)
    tareas = modulo.construir_tareas(modulo.Configuracion(), DryRunStorage(), T0)
    tarea = next(t for t in tareas if t.nombre == "tiempo_real")

    await tarea.funcion()
    await tarea.funcion()

    assert guardados == [True, False]


@pytest.mark.asyncio
@pytest.mark.parametrize("respuesta", [httpx.Response(200), httpx.ConnectError("sin red")])
async def test_tiempo_real_avisa_de_que_funciona(
    monkeypatch: pytest.MonkeyPatch, respuesta: httpx.Response | Exception
):
    """Given: una dirección de aviso. When: la captura va bien. Then: avisa, y si no puede sigue."""

    async def capturar(_storage: object, *, guardar_snapshot: bool) -> ResultadoTiempoReal:
        return ResultadoTiempoReal(T0, None, 0, 0)

    monkeypatch.setattr(modulo, "capturar_tiempo_real", capturar)
    config = modulo.Configuracion.desde_entorno({"PING_INGESTA_URL": "https://avisos.test/abc"})
    tarea = next(
        t for t in modulo.construir_tareas(config, DryRunStorage(), T0) if t.nombre == "tiempo_real"
    )

    with respx.mock:
        ruta = respx.get("https://avisos.test/abc").mock(side_effect=[respuesta])
        await tarea.funcion()

    assert ruta.call_count == 1


@pytest.mark.asyncio
async def test_tiempo_real_no_avisa_si_la_captura_falla(monkeypatch: pytest.MonkeyPatch):
    """Given: una dirección de aviso. When: la captura falla. Then: no se llama."""

    async def capturar(_storage: object, *, guardar_snapshot: bool) -> ResultadoTiempoReal:
        raise RuntimeError("Renfe no responde")

    monkeypatch.setattr(modulo, "capturar_tiempo_real", capturar)
    config = modulo.Configuracion(ping_url="https://avisos.test/abc")
    tarea = next(
        t for t in modulo.construir_tareas(config, DryRunStorage(), T0) if t.nombre == "tiempo_real"
    )

    with respx.mock(assert_all_called=False):
        ruta = respx.get("https://avisos.test/abc")
        with pytest.raises(RuntimeError):
            await tarea.funcion()

    assert not ruta.called


# endregion
