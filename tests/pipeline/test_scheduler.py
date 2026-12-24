"""Tests del programador de la ingesta."""

from datetime import UTC, datetime, time, timedelta
from typing import Any
from unittest.mock import Mock, create_autospec

import httpx
import pytest
import respx

from src.pipeline import scheduler as modulo
from src.storage.almacen import Almacen

AHORA = datetime(2026, 2, 20, 10, 0, tzinfo=UTC)  # 11:00 en Madrid (invierno)
MINUTO = timedelta(minutes=1)
PING = "https://avisos.example/abc"


def _tareas(**opciones: Any) -> dict[str, modulo.Tarea]:
    almacen = create_autospec(Almacen, instance=True)
    return {t.nombre: t for t in modulo.crear_tareas(almacen, AHORA, **opciones)}


@pytest.fixture
def capturar_retrasos(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Captura de retrasos que no hace nada."""
    captura = Mock()
    monkeypatch.setattr(modulo, "capturar_retrasos", captura)
    return captura


# region Turnos


@pytest.mark.parametrize(
    ("ahora", "hora", "esperado"),
    [
        (AHORA, time(15, 0), datetime(2026, 2, 20, 14, 0, tzinfo=UTC)),
        (AHORA, time(3, 20), datetime(2026, 2, 21, 2, 20, tzinfo=UTC)),
        (AHORA, time(11, 0), datetime(2026, 2, 21, 10, 0, tzinfo=UTC)),
        # El 29 de marzo, a las 02:00 los relojes pasan a las 03:00.
        (
            datetime(2026, 3, 28, 23, 0, tzinfo=UTC),
            time(3, 20),
            datetime(2026, 3, 29, 1, 20, tzinfo=UTC),
        ),
    ],
    ids=["hoy", "mañana", "justo ahora", "cambio de hora"],
)
def test_a_diario(ahora: datetime, hora: time, esperado: datetime):
    """Given: una hora de Madrid. When: se pide el turno. Then: la próxima vez que sea esa hora."""
    assert modulo.a_diario(hora)(ahora) == esperado


def test_al_arrancar_se_lanza_todo_y_primero_los_horarios():
    """Given: una base vacía. When: arranca. Then: antes de los retrasos se cargan los trenes."""
    tareas = _tareas()

    assert list(tareas) == ["gtfs", "retrasos", "posiciones", "avisos", "calculo"]
    assert {tarea.proxima for tarea in tareas.values()} == {AHORA}


def test_sin_ejecutar_al_arrancar_cada_tarea_espera_su_turno():
    """Given: al_arrancar=False. When: se crean las tareas. Then: ninguna toca todavía."""
    tareas = _tareas(al_arrancar=False, capturas_repo="o/r")

    assert {tarea.nombre: tarea.proxima for tarea in tareas.values()} == {
        "gtfs": datetime(2026, 2, 21, 2, 20, tzinfo=UTC),
        "retrasos": AHORA + MINUTO,
        "posiciones": AHORA + MINUTO / 2,
        "avisos": AHORA + 60 * MINUTO,
        "calculo": AHORA + 5 * MINUTO,
        "huecos": AHORA + 60 * MINUTO,
    }


# endregion

# region Ejecución


def test_ejecutar_siguiente(monkeypatch: pytest.MonkeyPatch):
    """Given: tres tareas y una falla. When: se ejecutan. Then: por turno, y ninguna se pierde."""
    esperas: list[float] = []
    monkeypatch.setattr(modulo.reloj, "sleep", esperas.append)
    ahora = datetime.now(UTC)
    hechas: list[str] = []

    def tarea(nombre: str, proxima: datetime, *, falla: bool = False) -> modulo.Tarea:
        def funcion() -> None:
            hechas.append(nombre)
            if falla:
                raise RuntimeError("fallo de prueba")

        return modulo.Tarea(nombre, funcion, modulo.cada(60 * MINUTO), proxima)

    tareas = [
        tarea("futura", ahora + 5 * MINUTO),
        tarea("rota", ahora, falla=True),
        tarea("sana", ahora),
    ]
    for _ in tareas:
        modulo.ejecutar_siguiente(tareas)

    assert hechas == ["rota", "sana", "futura"]
    assert esperas == [pytest.approx(300, abs=5)]
    assert all(t.proxima >= ahora + 60 * MINUTO for t in tareas)


def test_la_copia_en_disco_no_se_guarda_en_cada_captura(
    capturar_retrasos: Mock, monkeypatch: pytest.MonkeyPatch
):
    """Given: una captura por minuto. When: se repite. Then: solo guarda copia si ya toca."""
    tarea = _tareas()["retrasos"]

    tarea.funcion()
    tarea.funcion()
    monkeypatch.setattr(modulo, "CADA_COPIA", timedelta(0))
    tarea.funcion()

    guardadas = [llamada.kwargs["guardar_copia"] for llamada in capturar_retrasos.call_args_list]
    assert guardadas == [True, False, True]


@pytest.mark.usefixtures("capturar_retrasos")
@pytest.mark.parametrize("respuesta", [httpx.Response(200), httpx.ConnectError("sin red")])
@respx.mock
def test_tras_capturar_avisa_de_que_funciona(respuesta: httpx.Response | Exception):
    """Given: un servicio de vigilancia. When: la captura va bien. Then: le avisa, si puede."""
    ruta = respx.get(PING).mock(side_effect=[respuesta])

    _tareas(ping_url=PING)["retrasos"].funcion()

    assert ruta.call_count == 1


@respx.mock(assert_all_called=False)
def test_si_la_captura_falla_no_avisa(respx_mock: respx.MockRouter, capturar_retrasos: Mock):
    """Given: un servicio de vigilancia. When: la captura falla. Then: no recibe la llamada."""
    ruta = respx_mock.get(PING)
    capturar_retrasos.side_effect = RuntimeError("Renfe no responde")

    with pytest.raises(RuntimeError):
        _tareas(ping_url=PING)["retrasos"].funcion()

    assert not ruta.called


# endregion
