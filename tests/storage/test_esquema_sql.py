"""Tests de las migraciones contra un PostgreSQL real.

Necesitan `TEST_DATABASE_URL`, con un usuario que pueda crear bases y roles; sin ella se
omiten. Cada ejecución crea su propia base y la borra al terminar.
"""

import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import cast
from uuid import uuid4

import psycopg
import pytest
from psycopg import conninfo, sql
from psycopg.types.json import Jsonb

from src.storage.migrations import aplicar_migraciones, listar_migraciones

URL_ADMIN = os.environ.get("TEST_DATABASE_URL", "")

pytestmark = pytest.mark.skipif(not URL_ADMIN, reason="requiere TEST_DATABASE_URL")

Conexion = psycopg.Connection[tuple[object, ...]]

#: Imita lo que hace Supabase antes de las migraciones: roles y privilegios por defecto.
SQL_SUPABASE = """
do $$
declare rol text;
begin
    foreach rol in array array['anon', 'authenticated', 'service_role'] loop
        if not exists (select 1 from pg_roles where rolname = rol) then
            execute format('create role %I nologin', rol);
        end if;
    end loop;
end $$;
grant usage on schema public to anon, authenticated, service_role;
alter default privileges in schema public
    grant all on tables to anon, authenticated, service_role;
"""

#: 13:00 en Madrid.
AHORA = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
#: Tiempo entre capturas.
INTERVALO = timedelta(minutes=15)


@pytest.fixture(scope="module")
def url_base() -> Iterator[str]:
    """Base de datos temporal con las migraciones aplicadas."""
    nombre = f"open_tren_test_{uuid4().hex[:12]}"
    with psycopg.connect(URL_ADMIN, autocommit=True) as admin:
        admin.execute(sql.SQL("create database {}").format(sql.Identifier(nombre)))
        try:
            url = conninfo.make_conninfo(URL_ADMIN, dbname=nombre)
            with psycopg.connect(url, autocommit=True) as conn:
                conn.execute(SQL_SUPABASE)
            assert len(aplicar_migraciones(url)) >= 2
            assert aplicar_migraciones(url) == []
            yield url
        finally:
            admin.execute(sql.SQL("drop database {} with (force)").format(sql.Identifier(nombre)))


@pytest.fixture
def conn(url_base: str) -> Iterator[Conexion]:
    """Conexión cuyos cambios se deshacen al terminar el test."""
    with psycopg.connect(url_base) as conexion:
        yield conexion
        conexion.rollback()


def _insertar(
    conn: Conexion, codigo: str, fecha: str, salida: str, llegada: str, delay: int = 0
) -> None:
    conn.execute(
        "insert into circulaciones"
        " (trip_id, codigo_tren, fecha, hora_salida, hora_llegada, delay_segundos)"
        " values (%s, %s, %s, %s, %s, %s)",
        (f"{codigo}2026-12-01", codigo, fecha, salida, llegada, delay),
    )


def _delay(conn: Conexion, codigo: str) -> object:
    fila = conn.execute(
        "select delay_segundos from circulaciones where codigo_tren = %s", (codigo,)
    ).fetchone()
    assert fila is not None
    return fila[0]


def _reiniciar(conn: Conexion, presentes: list[str], ahora: datetime = AHORA) -> object:
    fila = conn.execute(
        "select reiniciar_delays_ausentes(%s::text[], %s)", (presentes, ahora)
    ).fetchone()
    assert fila is not None
    return fila[0]


def _actualizar(conn: Conexion, *datos: dict[str, object], ahora: datetime = AHORA) -> object:
    fila = conn.execute("select actualizar_delays(%s, %s)", (Jsonb(list(datos)), ahora)).fetchone()
    assert fila is not None
    return fila[0]


def test_ausente_dos_capturas_se_reinicia_y_finalizado_se_conserva(conn: Conexion):
    """Given: tres trenes con retraso. When: dos faltan dos veces. Then: cambia el que circula."""
    _insertar(conn, "en_curso", "2026-12-21", "12:00", "14:00", 600)
    _insertar(conn, "finalizado", "2026-12-21", "10:00", "12:55", 600)
    _insertar(conn, "presente", "2026-12-21", "12:00", "14:00", 600)

    assert _reiniciar(conn, ["presente"]) == 0
    assert _delay(conn, "en_curso") == 600

    assert _reiniciar(conn, ["presente"], AHORA + INTERVALO) == 1
    assert _delay(conn, "en_curso") == 0
    assert _delay(conn, "finalizado") == 600
    assert _delay(conn, "presente") == 600


def test_feed_incompleto_una_vez_no_borra_retrasos(conn: Conexion):
    """Given: un tren falta y reaparece. When: vuelve a faltar. Then: la cuenta empieza de cero."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00", 600)

    _reiniciar(conn, ["otro"])
    assert _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 600}) == 1
    _reiniciar(conn, ["t"], AHORA + INTERVALO)
    assert _reiniciar(conn, ["otro"], AHORA + 2 * INTERVALO) == 0

    assert _delay(conn, "t") == 600


def test_dos_ausencias_seguidas_en_un_minuto_no_reinician(conn: Conexion):
    """Given: una captura por minuto. When: falta dos seguidas. Then: espera 10 minutos."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00", 600)

    _reiniciar(conn, ["otro"])
    assert _reiniciar(conn, ["otro"], AHORA + timedelta(minutes=1)) == 0
    assert _delay(conn, "t") == 600

    assert _reiniciar(conn, ["otro"], AHORA + timedelta(minutes=10)) == 1
    assert _delay(conn, "t") == 0


def test_misma_captura_repetida_no_cuenta_dos_veces(conn: Conexion):
    """Given: un tren ausente. When: se procesa dos veces el mismo instante. Then: no cambia."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00", 600)

    _reiniciar(conn, ["otro"])
    assert _reiniciar(conn, ["otro"]) == 0

    assert _delay(conn, "t") == 600


def test_segunda_ausencia_tras_la_llegada_tambien_reinicia(conn: Conexion):
    """Given: falta 5 min antes de llegar. When: sigue faltando después. Then: se reinicia."""
    _insertar(conn, "t", "2026-12-21", "12:00", "13:05", 600)

    _reiniciar(conn, ["otro"])
    assert _reiniciar(conn, ["otro"], AHORA + INTERVALO) == 1

    assert _delay(conn, "t") == 0


def test_ausente_adelantado_conserva_su_adelanto(conn: Conexion):
    """Given: un tren adelantado. When: falta antes de su hora de llegada. Then: no cambia."""
    _insertar(conn, "adelantado", "2026-12-21", "12:00", "14:00", -300)

    _reiniciar(conn, ["otro"])
    assert _reiniciar(conn, ["otro"], AHORA + INTERVALO) == 0
    assert _delay(conn, "adelantado") == -300


@pytest.mark.parametrize(
    ("primera_ausencia", "esperado"),
    [
        (datetime(2026, 12, 21, 23, 0, tzinfo=UTC), 0),
        (datetime(2026, 12, 22, 0, 0, tzinfo=UTC), 600),
    ],
    ids=["00:00-aun-circula", "01:00-ya-ha-llegado"],
)
def test_tren_nocturno_llega_al_dia_siguiente(
    conn: Conexion, primera_ausencia: datetime, esperado: int
):
    """Given: un tren 23:50-00:52. When: falta del feed. Then: la llegada es la del día 22."""
    _insertar(conn, "nocturno", "2026-12-21", "23:50", "00:52", 600)

    _reiniciar(conn, ["otro"], primera_ausencia)
    _reiniciar(conn, ["otro"], primera_ausencia + INTERVALO)

    assert _delay(conn, "nocturno") == esperado


def test_cancelacion_se_guarda_y_sobrevive_a_la_ausencia(conn: Conexion):
    """Given: un tren con retraso. When: se cancela y sale del feed. Then: sigue cancelado."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00", 600)
    consulta = "select cancelado, delay_segundos from circulaciones"
    cancelacion: dict[str, object] = {"codigo_tren": "t", "delay_segundos": None, "cancelado": True}

    assert _actualizar(conn, cancelacion) == 1
    assert _actualizar(conn, cancelacion) == 0
    _reiniciar(conn, ["otro"])
    _reiniciar(conn, ["otro"], AHORA + INTERVALO)
    assert conn.execute(consulta).fetchone() == (True, 0)

    _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 60, "cancelado": False})
    assert conn.execute(consulta).fetchone() == (False, 60)


def test_actualizar_delays_no_crea_viajes(conn: Conexion):
    """Given: un viaje conocido. When: llega otro desconocido. Then: solo se toca el conocido."""
    _insertar(conn, "conocido", "2026-12-21", "12:00", "14:00", 0)

    total = _actualizar(
        conn,
        {"codigo_tren": "conocido", "delay_segundos": 60},
        {"codigo_tren": "desconocido", "delay_segundos": 60},
    )

    assert total == 1
    assert conn.execute("select count(*) from circulaciones").fetchone() == (1,)


# region Fecha de servicio


def _delays_por_dia(conn: Conexion, codigo: str) -> dict[str, object]:
    filas = conn.execute(
        "select fecha::text, delay_segundos from circulaciones where codigo_tren = %s", (codigo,)
    ).fetchall()
    return {str(fecha): delay for fecha, delay in filas}


@pytest.mark.parametrize(
    ("ahora", "esperado"),
    [
        (datetime(2026, 12, 21, 13, 0, tzinfo=UTC), "2026-12-21"),
        (datetime(2026, 12, 21, 11, 30, tzinfo=UTC), "2026-12-21"),
        (datetime(2026, 12, 21, 9, 0, tzinfo=UTC), None),
        (datetime(2026, 12, 21, 17, 0, tzinfo=UTC), "2026-12-21"),
        (datetime(2026, 12, 21, 23, 0, tzinfo=UTC), None),
    ],
    ids=["en-ruta", "antes-de-salir", "horas-antes", "recien-llegado", "restos-del-feed"],
)
def test_retraso_va_al_servicio_en_curso(conn: Conexion, ahora: datetime, esperado: str | None):
    """Given: un tren diario 13:00-16:00. When: llega un retraso. Then: solo al que circula."""
    for dia in ("2026-12-20", "2026-12-21", "2026-12-22"):
        _insertar(conn, "t", dia, "13:00", "16:00")

    _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 60}, ahora=ahora)

    con_retraso = [dia for dia, delay in _delays_por_dia(conn, "t").items() if delay == 60]
    assert con_retraso == ([esperado] if esperado else [])


def test_retraso_de_madrugada_va_al_servicio_de_ayer(conn: Conexion):
    """Given: un tren 22:00-00:52. When: a las 00:30 llega un retraso. Then: es el de ayer."""
    for dia in ("2026-12-20", "2026-12-21"):
        _insertar(conn, "t", dia, "22:00", "00:52")
    ahora = datetime(2026, 12, 20, 23, 30, tzinfo=UTC)

    _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 60}, ahora=ahora)

    assert _delays_por_dia(conn, "t") == {"2026-12-20": 60, "2026-12-21": 0}


def test_tren_con_mucho_retraso_sigue_en_su_dia(conn: Conexion):
    """Given: llegada a las 23:00. When: a las 03:30 lleva 5 h de retraso. Then: es el de ayer."""
    _insertar(conn, "t", "2026-12-20", "20:00", "23:00")
    ahora = datetime(2026, 12, 21, 2, 30, tzinfo=UTC)

    assert _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 60}, ahora=ahora) == 0
    assert _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 18000}, ahora=ahora) == 1


@pytest.mark.parametrize(
    ("ahora", "visto", "esperado"),
    [
        (datetime(2026, 12, 21, 5, 0, tzinfo=UTC), False, "2026-12-21"),
        (datetime(2026, 12, 20, 23, 30, tzinfo=UTC), False, "2026-12-20"),
        (datetime(2026, 12, 21, 22, 30, tzinfo=UTC), False, "2026-12-21"),
        (datetime(2026, 12, 21, 22, 30, tzinfo=UTC), True, None),
    ],
    ids=["horas-antes", "recien-pasada-medianoche", "de-noche", "de-noche-visto"],
)
def test_cancelacion_va_al_servicio_mas_cercano(
    conn: Conexion, ahora: datetime, visto: bool, esperado: str | None
):
    """Given: un tren diario 19:30-22:10. When: se cancela. Then: el servicio más próximo."""
    for dia in ("2026-12-20", "2026-12-21"):
        _insertar(conn, "t", dia, "19:30", "22:10")
    if visto:
        conn.execute("update circulaciones set proxima_parada = '17000'")

    _actualizar(conn, {"codigo_tren": "t", "cancelado": True}, ahora=ahora)

    filas = conn.execute("select fecha::text from circulaciones where cancelado").fetchall()
    assert filas == ([(esperado,)] if esperado else [])


@pytest.mark.parametrize(("visto", "cancelado"), [(True, 0), (False, 1)])
def test_cancelacion_no_afecta_a_un_tren_que_ya_circulo(
    conn: Conexion, visto: bool, cancelado: int
):
    """Given: un tren terminado hace horas. When: se cancela. Then: solo si nunca se vio."""
    _insertar(conn, "t", "2026-12-21", "06:00", "08:00")
    if visto:
        conn.execute("update circulaciones set proxima_parada = '17000'")

    assert _actualizar(conn, {"codigo_tren": "t", "cancelado": True}) == cancelado


@pytest.mark.parametrize("cancelacion_primero", [True, False])
@pytest.mark.parametrize(
    ("proxima_parada", "esperado"), [("17000", (False, 600)), (None, (True, 0))]
)
def test_cancelacion_y_retraso_en_la_misma_captura(
    conn: Conexion, cancelacion_primero: bool, proxima_parada: str | None, esperado: object
):
    """Given: los dos a la vez. When: se actualiza. Then: con parada es una supresión parcial."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    retraso = {"delay_segundos": 600, "cancelado": False, "proxima_parada": proxima_parada}
    datos: list[dict[str, object]] = [
        {"codigo_tren": "t", "cancelado": True},
        {"codigo_tren": "t", **retraso},
    ]

    _actualizar(conn, *(datos if cancelacion_primero else datos[::-1]))

    consulta = "select cancelado, delay_segundos from circulaciones"
    assert conn.execute(consulta).fetchone() == esperado


@pytest.mark.parametrize(("proxima_parada", "cancelado"), [("17000", True), ("04040", False)])
def test_cancelacion_tras_salir_no_borra_el_viaje(
    conn: Conexion, proxima_parada: str, cancelado: bool
):
    """Given: un tren visto en ruta. When: solo queda su cancelación. Then: conserva el retraso."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    conn.execute(
        "insert into paradas values ('17000', 'Madrid', 40, -3), ('04040', 'Zaragoza', 41, -1)"
    )
    conn.execute(
        "insert into horarios values"
        " ('t', '2026-12-21', 1, '17000', '2026-12-21 11:00Z', '2026-12-21 11:00Z'),"
        " ('t', '2026-12-21', 2, '04040', '2026-12-21 13:00Z', '2026-12-21 13:00Z')"
    )
    _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 600, "proxima_parada": proxima_parada})

    _actualizar(conn, {"codigo_tren": "t", "cancelado": True})

    fila = conn.execute("select cancelado, delay_segundos from circulaciones").fetchone()
    assert fila == (cancelado, 0 if cancelado else 600)


# endregion

# region Histórico de retrasos


def test_observaciones_solo_guarda_los_cambios(conn: Conexion):
    """Given: cinco capturas. When: solo cambian tres. Then: tres observaciones."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    capturas = [("A", 0), ("A", 0), ("A", 120), ("B", 120), ("B", 120)]

    for minuto, (parada, delay) in enumerate(capturas):
        _actualizar(
            conn,
            {"codigo_tren": "t", "delay_segundos": delay, "proxima_parada": parada},
            ahora=AHORA + timedelta(minutes=minuto),
        )

    filas = conn.execute(
        "select parada_id, delay_segundos from observaciones order by capturado_en"
    ).fetchall()
    # La primera se guarda aunque el retraso sea 0: el tren ha aparecido en el feed.
    assert filas == [("A", 0), ("A", 120), ("B", 120)]


def test_actualizacion_sin_parada_conserva_la_ultima(conn: Conexion):
    """Given: un tren con próxima parada. When: llega un retraso sin parada. Then: se mantiene."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 60, "proxima_parada": "A"})

    _actualizar(conn, {"codigo_tren": "t", "delay_segundos": 90}, ahora=AHORA + INTERVALO)

    fila = conn.execute("select proxima_parada, delay_segundos from circulaciones").fetchone()
    assert fila == ("A", 90)


def _paradas_t(conn: Conexion) -> None:
    """Horario del tren `t` por A (12:00), B (13:00) y C (14:00), hora de Madrid."""
    conn.execute(
        "insert into paradas values ('A', 'A', 40, -3), ('B', 'B', 41, -3), ('C', 'C', 42, -3)"
    )
    conn.execute(
        "insert into horarios select 't', '2026-12-21', n, chr(64 + n), h, h"
        " from generate_series(1, 3) as n,"
        " lateral (select '2026-12-21 10:00Z'::timestamptz + n * interval '1 hour' as h) as x"
    )


@pytest.mark.parametrize(
    ("minutos", "delay", "esperada"), [(-30, 0, "B"), (0, 0, "B"), (10, 0, "C"), (10, 900, "B")]
)
def test_deduce_la_proxima_parada_si_el_feed_no_la_dice(
    conn: Conexion, minutos: int, delay: int, esperada: str
):
    """Given: un retraso sin parada. When: se guarda. Then: la primera a la que no ha llegado."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    _paradas_t(conn)

    _actualizar(
        conn,
        {"codigo_tren": "t", "delay_segundos": delay},
        ahora=AHORA + timedelta(minutes=minutos),
    )

    fila = conn.execute("select parada_id from observaciones").fetchone()
    assert fila == (esperada,)


def test_una_captura_antigua_solo_completa_el_historico(conn: Conexion):
    """Given: un tren ya actualizado. When: llega una captura anterior. Then: no se pisa."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    ultima: dict[str, object] = {"codigo_tren": "t", "delay_segundos": 600, "proxima_parada": "B"}
    _actualizar(conn, ultima)
    antes = AHORA - timedelta(minutes=30)

    antigua: dict[str, object] = {"codigo_tren": "t", "delay_segundos": 120, "proxima_parada": "A"}
    assert _actualizar(conn, antigua, ahora=antes) == 0
    assert _actualizar(conn, {"codigo_tren": "t", "cancelado": True}, ahora=antes) == 0
    _reiniciar(conn, ["otro"], antes)
    _reiniciar(conn, ["otro"], antes + INTERVALO)
    _actualizar(conn, ultima, ahora=AHORA + INTERVALO)

    fila = conn.execute(
        "select delay_segundos, proxima_parada, cancelado from circulaciones"
    ).fetchone()
    assert fila == (600, "B", False)
    filas = conn.execute(
        "select parada_id, delay_segundos from observaciones order by capturado_en"
    ).fetchall()
    assert filas == [("A", 120), ("B", 600)]


def test_una_captura_antigua_no_reinicia_dias_posteriores(conn: Conexion):
    """Given: un retraso de hoy. When: se importa una captura de hace meses. Then: sigue."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00", 600)
    antigua = AHORA - timedelta(days=90)

    _reiniciar(conn, ["otro"], antigua)
    _reiniciar(conn, ["otro"], antigua + INTERVALO)

    assert _delay(conn, "t") == 600


# endregion

# region Carga del GTFS


def _con_datos(conn: Conexion, codigo: str = "t") -> object:
    fila = conn.execute(
        "select con_datos from circulaciones where codigo_tren = %s", (codigo,)
    ).fetchone()
    assert fila is not None
    return fila[0]


def test_con_datos_solo_si_el_feed_ha_informado_del_retraso(conn: Conexion):
    """Given: tres trenes. When: uno llega puntual y otro cancelado. Then: solo uno con datos."""
    for codigo in ("t", "cancelado", "ausente"):
        _insertar(conn, codigo, "2026-12-21", "12:00", "14:00")

    _actualizar(
        conn,
        {"codigo_tren": "t", "delay_segundos": 0, "proxima_parada": "B"},
        {"codigo_tren": "cancelado", "cancelado": True},
    )

    assert [_con_datos(conn, c) for c in ("t", "cancelado", "ausente")] == [True, False, False]


def _ruta(conn: Conexion, route_id: str, tipo: str, *codigos: str) -> None:
    conn.execute("insert into rutas values (%s, %s, 'A', 'C')", (route_id, tipo))
    conn.execute(
        "update circulaciones set route_id = %s where codigo_tren = any(%s)",
        (route_id, list(codigos)),
    )


def _observar(conn: Conexion, codigo: str, **retrasos: int) -> None:
    for minuto, (parada, delay) in enumerate(retrasos.items()):
        conn.execute(
            "insert into observaciones values (%s, '2026-12-21', %s, %s, %s)",
            (codigo, AHORA + timedelta(minutes=minuto), parada, delay),
        )


def _calcular(conn: Conexion) -> list[object]:
    """Calcula los retrasos del 21 y devuelve los del tren `t`, parada a parada."""
    conn.execute("select calcular_retrasos('2026-12-21')")
    filas = conn.execute(
        "select delay_segundos from horarios where codigo_tren = 't' order by orden"
    ).fetchall()
    return [delay for (delay,) in filas]


def test_calcular_retrasos_interpola_las_paradas_sin_observar(conn: Conexion):
    """Given: un tren visto en A y C. When: se calcula dos veces. Then: B queda a medias."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    _paradas_t(conn)
    _observar(conn, "t", A=0, C=600)

    assert _calcular(conn) == [0, 300, 600]
    assert _calcular(conn) == [0, 300, 600]


def test_calcular_retrasos_ignora_lo_que_no_se_sabe(conn: Conexion):
    """Given: un tren visto solo en B. When: se calcula. Then: solo B, y nada si se cancela."""
    _insertar(conn, "t", "2026-12-21", "12:00", "14:00")
    _paradas_t(conn)
    _observar(conn, "t", B=120)

    assert _calcular(conn) == [None, 120, None]

    conn.execute("update circulaciones set cancelado = true")
    assert _calcular(conn) == [None, None, None]


def _cargar(conn: Conexion, fecha: str, *codigos: str, llegada: int = 36000) -> object:
    conn.execute(
        "insert into paradas values ('A', 'A', 40, -3), ('B', 'B', 41, -3) on conflict do nothing"
    )
    circulaciones = [
        {
            "codigo_tren": c,
            "trip_id": f"{c}2026-12-01",
            "hora_salida": "08:00",
            "hora_llegada": "10:00",
        }
        for c in codigos
    ]
    horarios = [
        {"codigo_tren": c, "orden": orden, "parada_id": parada, "llegada": hora, "salida": hora}
        for c in codigos
        for orden, parada, hora in ((1, "A", 28800), (2, "B", llegada))
    ]
    fila = conn.execute(
        "select cargar_dia(%s, %s, %s)", (fecha, Jsonb(circulaciones), Jsonb(horarios))
    ).fetchone()
    assert fila is not None
    return fila[0]


def test_cargar_dia_es_repetible_y_conserva_el_tiempo_real(conn: Conexion):
    """Given: un día cargado con un retraso. When: se vuelve a cargar. Then: sigue el retraso."""
    assert _cargar(conn, "2026-12-21", "t") == 1
    conn.execute("update circulaciones set delay_segundos = 600, proxima_parada = 'B'")

    assert _cargar(conn, "2026-12-21", "t", llegada=39600) == 1

    assert _delay(conn, "t") == 600
    filas = conn.execute(
        "select orden, parada_id, (llegada at time zone 'Europe/Madrid')::text from horarios"
        " order by orden"
    ).fetchall()
    assert filas == [(1, "A", "2026-12-21 08:00:00"), (2, "B", "2026-12-21 11:00:00")]


def test_cargar_dia_borra_los_servicios_retirados(conn: Conexion):
    """Given: tres trenes. When: el GTFS solo trae uno. Then: se borra el que nunca se vio."""
    _cargar(conn, "2026-12-21", "sigue", "retirado", "visto")
    _cargar(conn, "2026-12-22", "retirado")
    conn.execute("update circulaciones set proxima_parada = 'A' where codigo_tren = 'visto'")

    _cargar(conn, "2026-12-21", "sigue")

    filas = conn.execute(
        "select codigo_tren, fecha::text from circulaciones order by fecha, codigo_tren"
    ).fetchall()
    assert filas == [
        ("sigue", "2026-12-21"),
        ("visto", "2026-12-21"),
        ("retirado", "2026-12-22"),
    ]


@pytest.mark.parametrize(
    ("fecha", "llegada", "esperado"),
    [
        ("2026-12-21", 25 * 3600, "2026-12-22 01:00:00"),
        ("2026-03-29", 10 * 3600, "2026-03-29 10:00:00"),
        ("2026-10-25", 10 * 3600, "2026-10-25 10:00:00"),
    ],
    ids=["pasa-de-medianoche", "empieza-el-verano", "acaba-el-verano"],
)
def test_cargar_dia_calcula_las_horas_en_madrid(
    conn: Conexion, fecha: str, llegada: int, esperado: str
):
    """Given: horas GTFS. When: se cargan. Then: la hora local es la publicada."""
    _cargar(conn, fecha, "t", llegada=llegada)

    fila = conn.execute(
        "select (llegada at time zone 'Europe/Madrid')::text from horarios where orden = 2"
    ).fetchone()
    assert fila == (esperado,)


# endregion

# region Posiciones


def _posicion(vehiculo: str, codigo: str, parada: str | None = None) -> dict[str, object]:
    return {
        "vehiculo_id": vehiculo,
        "codigo_tren": codigo,
        "latitud": 40.5,
        "longitud": -3.5,
        "estado": "IN_TRANSIT_TO",
        "parada_id": parada,
    }


def _actualizar_posiciones(conn: Conexion, *posiciones: dict[str, object]) -> object:
    fila = conn.execute(
        "select actualizar_posiciones(%s, %s)", (Jsonb(list(posiciones)), AHORA)
    ).fetchone()
    assert fila is not None
    return fila[0]


def test_posiciones_una_por_vehiculo_con_la_mejor_variante(conn: Conexion):
    """Given: un vehículo con tres variantes. When: se actualiza. Then: la que tiene parada."""
    _insertar(conn, "t1", "2026-12-21", "12:00", "14:00")
    _insertar(conn, "t2", "2026-12-21", "12:00", "16:00")

    total = _actualizar_posiciones(
        conn, _posicion("t", "desconocido", "A"), _posicion("t", "t1"), _posicion("t", "t2", "A")
    )

    assert total == 1
    fila = conn.execute("select codigo_tren, fecha::text from posiciones").fetchone()
    assert fila == ("t2", "2026-12-21")


def test_posiciones_borra_los_que_desaparecen(conn: Conexion):
    """Given: dos vehículos. When: la captura trae uno, y luego ninguno. Then: se borran."""
    _actualizar_posiciones(conn, _posicion("a", "a"), _posicion("b", "b"))

    _actualizar_posiciones(conn, _posicion("b", "b"))
    # Sin servicio en el GTFS (tren añadido) no hay fecha, pero la posición se guarda.
    assert conn.execute("select vehiculo_id, fecha from posiciones").fetchall() == [("b", None)]

    assert _actualizar_posiciones(conn) == 0
    assert conn.execute("select count(*) from posiciones").fetchone() == (0,)


# endregion

# region Números de un mismo tren


def _tren(conn: Conexion, codigo: str, **horas: str) -> None:
    """Tren del 21 que pasa por cada parada a una hora de Madrid. Las paradas se crean si faltan."""
    paradas = list(horas.items())
    _insertar(conn, codigo, "2026-12-21", paradas[0][1], paradas[-1][1])
    for orden, (parada, hora) in enumerate(paradas, start=1):
        conn.execute(
            "insert into paradas values (%s, %s, 40, -3) on conflict do nothing", (parada, parada)
        )
        conn.execute(
            "insert into horarios select %s, '2026-12-21', %s, %s, h, h"
            " from (select ('2026-12-21 ' || %s)::timestamp at time zone 'Europe/Madrid' as h) as x",
            (codigo, orden, parada, hora),
        )


def _agrupar(conn: Conexion) -> dict[object, object]:
    """Agrupa los números del 21 y devuelve el principal de cada uno que lo tiene."""
    conn.execute("select agrupar_numeros('2026-12-21')")
    filas = conn.execute(
        "select codigo_tren, principal from circulaciones where principal is not null"
    ).fetchall()
    return {numero: principal for numero, principal in filas}


def _tren_con_dos_numeros(conn: Conexion) -> None:
    """El AVE 03162 A-B-C-D, que entre B y C se vende también como AVANT 34262."""
    _tren(conn, "031621", A="12:00", B="13:00", C="14:00", D="15:00")
    _tren(conn, "342621", B="13:00", C="14:00")
    _ruta(conn, "R1", "AVE", "031621")
    _ruta(conn, "R2", "AVANT", "342621")
    assert _agrupar(conn) == {"342621": "031621"}


def test_agrupa_los_numeros_contenidos_en_otro_tren(conn: Conexion):
    """Given: parte del recorrido o el mismo. When: se agrupa. Then: principal el más largo."""
    _tren(conn, "006221", A="12:00", B="13:00", C="14:00", D="15:00")
    _tren(conn, "006222", A="12:00", B="13:00", C="14:00")
    _tren(conn, "006223", B="13:04", D="15:00")
    _tren(conn, "350011", A="12:00", B="13:00", C="14:00", D="15:00")

    esperado = {"006222": "006221", "006223": "006221", "350011": "006221"}
    assert _agrupar(conn) == esperado
    assert _agrupar(conn) == esperado


def test_no_agrupa_trenes_distintos(conn: Conexion):
    """Given: horarios parecidos. When: se agrupa. Then: cada uno sigue siendo un tren."""
    _tren(conn, "022031", A="12:00", B="13:00", C="14:00")
    _tren(conn, "082111", A="11:53", B="12:53")  # sale siete minutos antes
    _tren(conn, "033933", B="13:00", C="14:00", D="15:00")  # sigue más allá
    _tren(conn, "033943", A="12:00", D="14:30")  # se separa a mitad de camino

    assert _agrupar(conn) == {}


def test_agrupa_con_el_del_mismo_numero_comercial(conn: Conexion):
    """Given: dos ramas que comparten A-B. When: se agrupa A-B. Then: va a la de su número."""
    _tren(conn, "041671", A="12:00", B="13:00", C="14:00", D="15:00")
    _tren(conn, "042671", A="12:00", B="13:00", E="14:00")
    _tren(conn, "042672", A="12:00", B="13:00")

    assert _agrupar(conn) == {"042672": "042671"}


def test_cargar_dia_agrupa_y_deshace_los_grupos_que_ya_no_valen(conn: Conexion):
    """Given: dos números iguales. When: el GTFS cambia uno de hora. Then: dejan de ir juntos."""
    _cargar(conn, "2026-12-21", "000011", "000021")
    principales = "select principal from circulaciones order by codigo_tren"
    assert conn.execute(principales).fetchall() == [(None,), ("000011",)]

    _cargar(conn, "2026-12-21", "000021", llegada=39600)
    conn.execute("update circulaciones set proxima_parada = 'A'")
    _cargar(conn, "2026-12-21", "000011")

    assert conn.execute(principales).fetchall() == [(None,), (None,)]


def test_el_retraso_de_cualquier_numero_va_al_principal(conn: Conexion):
    """Given: un tren con dos números. When: solo se ve el otro. Then: el retraso es del tren."""
    _tren_con_dos_numeros(conn)

    _actualizar(conn, {"codigo_tren": "342621", "delay_segundos": 300, "proxima_parada": "B"})
    assert (_delay(conn, "031621"), _delay(conn, "342621")) == (300, 0)
    assert conn.execute("select codigo_tren, parada_id from observaciones").fetchall() == [
        ("031621", "B")
    ]

    # Con los dos en la captura vale el suyo, venga en el orden que venga.
    _actualizar(
        conn,
        {"codigo_tren": "031621", "delay_segundos": 600, "proxima_parada": "B"},
        {"codigo_tren": "342621", "delay_segundos": 420, "proxima_parada": "C"},
        ahora=AHORA + INTERVALO,
    )
    assert _delay(conn, "031621") == 600


def test_cancelar_un_numero_secundario_no_cancela_el_tren(conn: Conexion):
    """Given: un tren con dos números. When: se cancela uno. Then: solo cuenta el principal."""
    _tren_con_dos_numeros(conn)
    cancelados = "select codigo_tren from circulaciones where cancelado"

    assert _actualizar(conn, {"codigo_tren": "342621", "cancelado": True}) == 0
    assert conn.execute(cancelados).fetchall() == []

    assert _actualizar(conn, {"codigo_tren": "031621", "cancelado": True}) == 1
    assert conn.execute(cancelados).fetchall() == [("031621",)]


def test_un_tren_esta_presente_con_cualquiera_de_sus_numeros(conn: Conexion):
    """Given: un tren con retraso. When: el feed solo trae su otro número. Then: no se reinicia."""
    _tren_con_dos_numeros(conn)
    conn.execute("update circulaciones set delay_segundos = 600 where principal is null")

    for captura in range(2):
        _reiniciar(conn, ["342621"], AHORA + captura * INTERVALO)
    assert _delay(conn, "031621") == 600

    for captura in range(2, 4):
        _reiniciar(conn, ["otro"], AHORA + captura * INTERVALO)
    assert _delay(conn, "031621") == 0


def test_la_posicion_es_la_del_tren_principal(conn: Conexion):
    """Given: un tren con dos números. When: el vehículo trae el otro. Then: es el principal."""
    _tren_con_dos_numeros(conn)

    _actualizar_posiciones(conn, _posicion("v", "342621", "B"))

    assert conn.execute("select codigo_tren from posiciones").fetchall() == [("031621",)]


# endregion

# region Búsqueda


def _buscar(
    conn: Conexion, campos: str = "numero subida bajada", **filtros: str
) -> list[tuple[object, ...]]:
    """Los `campos` de los trenes del 21 que encuentra `buscar_trenes`."""
    return [tuple(tren[c] for c in campos.split()) for tren in _busqueda(conn, **filtros)["trenes"]]


def _busqueda(conn: Conexion, **filtros: str) -> dict[str, list[dict[str, object]]]:
    argumentos = {"p_desde": "2026-12-21", "p_hasta": "2026-12-21"} | filtros
    nombres = sql.SQL(", ").join(
        sql.SQL("{} => {}").format(sql.Identifier(n), sql.Literal(v)) for n, v in argumentos.items()
    )
    fila = conn.execute(sql.SQL("select buscar_trenes({})").format(nombres)).fetchone()
    assert fila is not None
    return cast(dict[str, list[dict[str, object]]], fila[0])


@pytest.mark.parametrize(
    ("filtros", "esperado"),
    [
        ({"p_numero": "3162"}, ("031621", "A", "D")),
        ({"p_numero": "031621"}, ("031621", "A", "D")),
        ({"p_numero": "34262"}, ("342621", "B", "C")),
        ({"p_tipo": "ave"}, ("031621", "A", "D")),
        ({"p_tipo": "AVANT"}, ("342621", "B", "C")),
        ({"p_origen": "B"}, ("031621", "B", "D")),
        ({"p_destino": "C"}, ("031621", "A", "C")),
        ({"p_origen": "B", "p_destino": "D"}, ("031621", "B", "D")),
        ({"p_origen": "B", "p_destino": "C"}, ("031621", "B", "C")),
        ({"p_origen": "B", "p_destino": "C", "p_tipo": "AVANT"}, ("342621", "B", "C")),
        ({"p_origen": "C", "p_destino": "B"}, None),
        ({"p_origen": "A", "p_tipo": "AVANT"}, None),
        ({"p_numero": "316"}, None),
        ({}, None),  # no se sabe nada de él: solo sale si se busca
    ],
)
def test_buscar_por_numero_tipo_o_dos_paradas(
    conn: Conexion, filtros: dict[str, str], esperado: tuple[str, str, str] | None
):
    """Given: un tren con dos números. When: se busca. Then: sale una vez, con lo buscado."""
    _tren_con_dos_numeros(conn)
    conn.execute("set local role anon")

    assert _buscar(conn, **filtros) == ([esperado] if esperado else [])
    assert _buscar(conn, "codigo_tren", **filtros) == ([("031621",)] if esperado else [])


def test_buscar_da_el_retraso_y_los_tramos_del_trayecto_buscado(conn: Conexion):
    """Given: un tren visto en B y D. When: se buscan partes. Then: cada una con su retraso."""
    _tren_con_dos_numeros(conn)
    conn.execute("update circulaciones set delay_segundos = 900 where principal is null")
    _observar(conn, "031621", B=300, D=900)
    conn.execute("select calcular_retrasos('2026-12-21')")

    def retraso(**filtros: str) -> object:
        return _buscar(conn, "delay_segundos", **filtros)[0][0]

    assert retraso() == 900
    assert retraso(p_destino="C") == 600
    assert retraso(p_numero="34262") == 600
    assert _busqueda(conn, p_origen="B")["tramos"] == [
        {"parada_a": "B", "parada_b": "C", "trenes": 1, "delay_segundos": 600},
        {"parada_a": "C", "parada_b": "D", "trenes": 1, "delay_segundos": 900},
    ]


def test_buscar_distingue_lo_previsto_de_lo_que_no_se_sabe(conn: Conexion):
    """Given: un tren visto en C. When: se busca. Then: a D el último retraso; a B, ninguno."""
    _tren_con_dos_numeros(conn)
    conn.execute("update circulaciones set delay_segundos = 300 where principal is null")
    _observar(conn, "031621", C=300)
    conn.execute("select calcular_retrasos('2026-12-21')")

    assert _buscar(conn, "delay_segundos", p_destino="D") == [(300,)]
    assert _buscar(conn, "delay_segundos", p_destino="B") == [(None,)]

    conn.execute("update circulaciones set cancelado = true where principal is null")
    assert _buscar(conn, "delay_segundos cancelado") == [(None, True)]


def test_buscar_promedia_los_dos_sentidos_de_un_tramo(conn: Conexion):
    """Given: un tren de ida y otro de vuelta. When: se buscan. Then: un tramo con la media."""
    _tren(conn, "000011", A="12:00", B="13:00")
    _tren(conn, "000021", B="12:00", A="13:00")
    _observar(conn, "000011", B=100)
    _observar(conn, "000021", A=300)
    conn.execute("select calcular_retrasos('2026-12-21')")

    assert _busqueda(conn)["tramos"] == [
        {"parada_a": "A", "parada_b": "B", "trenes": 2, "delay_segundos": 200}
    ]


def test_destinos_desde_una_parada_intermedia(conn: Conexion):
    """Given: un tren A-B-C-D. When: se sale de B. Then: se llega a C y D, no a A."""
    _tren_con_dos_numeros(conn)
    conn.execute("set local role anon")

    consulta = "select destinos_desde(%s, '2026-12-21', '2026-12-21')"
    assert conn.execute(consulta, ("B",)).fetchone() == (["C", "D"],)
    assert conn.execute(consulta, ("D",)).fetchone() == ([],)


def test_cobertura_cuenta_los_que_debieron_salir(conn: Conexion):
    """Given: dos días guardados. When: lo consulta anon. Then: ni cancelados, ni repetidos, ni futuros."""
    _insertar(conn, "visto", "2026-02-20", "12:00", "14:00", 0)
    _insertar(conn, "no_visto", "2026-02-20", "12:00", "14:00", 0)
    _insertar(conn, "cancelado", "2026-02-20", "12:00", "14:00", 0)
    _insertar(conn, "repetido", "2026-02-20", "12:00", "14:00", 0)
    _insertar(conn, "futuro", "2100-02-20", "12:00", "14:00", 0)
    conn.execute("update circulaciones set con_datos = true where codigo_tren = 'visto'")
    conn.execute("update circulaciones set cancelado = true where codigo_tren = 'cancelado'")
    conn.execute("update circulaciones set principal = 'visto' where codigo_tren = 'repetido'")
    conn.execute("set local role anon")

    dias = conn.execute("select * from cobertura('2026-02-19', '2100-12-31')").fetchall()

    assert dias == [(date(2026, 2, 20), 2, 1)]


# endregion

# region Migración de datos existentes


def test_migrar_conserva_las_circulaciones_existentes():
    """Given: una base anterior con datos. When: se migra. Then: siguen, con la clave nueva."""
    anteriores = [ruta for version, ruta in listar_migraciones() if version < "20261222130000"]
    nuevas = [ruta for version, ruta in listar_migraciones() if version >= "20261222130000"]
    nombre = f"open_tren_test_{uuid4().hex[:12]}"
    with psycopg.connect(URL_ADMIN, autocommit=True) as admin:
        admin.execute(sql.SQL("create database {}").format(sql.Identifier(nombre)))
        try:
            url = conninfo.make_conninfo(URL_ADMIN, dbname=nombre)
            with psycopg.connect(url) as conn:
                conn.execute(SQL_SUPABASE)
                for ruta in anteriores:
                    conn.execute(ruta.read_bytes())
                _insertar(conn, "t", "2026-12-21", "12:00", "14:00", 600)
                for ruta in nuevas:
                    conn.execute(ruta.read_bytes())

                assert _delay(conn, "t") == 600
                _insertar(conn, "t", "2026-12-22", "12:00", "14:00")
        finally:
            admin.execute(sql.SQL("drop database {} with (force)").format(sql.Identifier(nombre)))


# endregion

# region Privilegios


@pytest.mark.parametrize("rol", ["anon", "authenticated"])
@pytest.mark.parametrize(
    "tabla",
    [
        "rutas",
        "circulaciones",
        "paradas",
        "horarios",
        "observaciones",
        "posiciones",
    ],
)
def test_roles_publicos_solo_tienen_select(conn: Conexion, rol: str, tabla: str):
    """Given: el esquema migrado. When: se miran los privilegios. Then: solo SELECT."""
    filas = conn.execute(
        "select privilege_type from information_schema.role_table_grants"
        " where table_schema = 'public' and grantee = %s and table_name = %s",
        (rol, tabla),
    ).fetchall()

    assert filas == [("SELECT",)]


@pytest.mark.parametrize("rol", ["anon", "authenticated"])
@pytest.mark.parametrize(
    "sentencia",
    [
        "truncate circulaciones",
        "delete from circulaciones",
        "truncate horarios, observaciones, posiciones",
        "select actualizar_delays('[]'::jsonb, now())",
        "select actualizar_posiciones('[]'::jsonb, now())",
        "select cargar_dia('2026-12-21', '[]'::jsonb, '[]'::jsonb)",
        "select reiniciar_delays_ausentes('{}'::text[], now())",
        "select agrupar_numeros('2026-12-21')",
        "select calcular_retrasos('2026-12-21')",
    ],
)
def test_roles_publicos_no_pueden_escribir(conn: Conexion, rol: str, sentencia: str):
    """Given: un rol público. When: intenta escribir. Then: permiso denegado."""
    conn.execute(sql.SQL("set local role {}").format(sql.Identifier(rol)))

    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute(sentencia.encode())


def test_anon_puede_leer(conn: Conexion):
    """Given: un viaje. When: lo consulta anon. Then: lo ve."""
    _insertar(conn, "visible", "2026-12-21", "12:00", "14:00", 0)
    conn.execute("set local role anon")

    assert conn.execute("select count(*) from circulaciones").fetchone() == (1,)


# endregion
