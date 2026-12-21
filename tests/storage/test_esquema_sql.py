"""Tests de las migraciones contra un PostgreSQL real.

Necesitan `TEST_DATABASE_URL`, con un usuario que pueda crear bases y roles; sin ella se
omiten. Cada ejecución crea su propia base y la borra al terminar.
"""

import os
from collections.abc import Iterator
from datetime import UTC, datetime
from uuid import uuid4

import psycopg
import pytest
from psycopg import conninfo, sql
from psycopg.types.json import Jsonb

from src.storage.migrations import aplicar_migraciones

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
    conn: Conexion, trip_id: str, fecha: str, salida: str, llegada: str, delay: int
) -> None:
    conn.execute(
        "insert into circulaciones"
        " (trip_id, codigo_tren, fecha, hora_salida, hora_llegada, delay_segundos)"
        " values (%s, %s, %s, %s, %s, %s)",
        (trip_id, trip_id, fecha, salida, llegada, delay),
    )


def _delay(conn: Conexion, trip_id: str) -> object:
    fila = conn.execute(
        "select delay_segundos from circulaciones where trip_id = %s", (trip_id,)
    ).fetchone()
    assert fila is not None
    return fila[0]


def _reiniciar(conn: Conexion, presentes: list[str], ahora: datetime = AHORA) -> object:
    fila = conn.execute(
        "select reiniciar_delays_ausentes(%s::text[], %s)", (presentes, ahora)
    ).fetchone()
    assert fila is not None
    return fila[0]


def test_ausente_antes_de_llegar_se_reinicia_y_finalizado_se_conserva(conn: Conexion):
    """Given: tres trenes con retraso. When: dos faltan del feed. Then: solo cambia el que circula."""
    _insertar(conn, "en_curso", "2026-12-21", "12:00", "14:00", 600)
    _insertar(conn, "finalizado", "2026-12-21", "10:00", "12:55", 600)
    _insertar(conn, "presente", "2026-12-21", "12:00", "14:00", 600)

    assert _reiniciar(conn, ["presente"]) == 1

    assert _delay(conn, "en_curso") == 0
    assert _delay(conn, "finalizado") == 600
    assert _delay(conn, "presente") == 600


def test_ausente_adelantado_conserva_su_adelanto(conn: Conexion):
    """Given: un tren adelantado. When: falta antes de su hora de llegada. Then: no cambia."""
    _insertar(conn, "adelantado", "2026-12-21", "12:00", "13:05", -300)

    assert _reiniciar(conn, ["otro"]) == 0
    assert _delay(conn, "adelantado") == -300


@pytest.mark.parametrize(
    ("hora_utc", "esperado"),
    [(23, 0), (0, 600)],
    ids=["00:00-aun-circula", "01:00-ya-ha-llegado"],
)
def test_tren_nocturno_llega_al_dia_siguiente(conn: Conexion, hora_utc: int, esperado: int):
    """Given: un tren 23:50-00:52. When: falta del feed. Then: la llegada es la del día 22."""
    _insertar(conn, "nocturno", "2026-12-21", "23:50", "00:52", 600)
    dia = 21 if hora_utc == 23 else 22

    _reiniciar(conn, ["otro"], datetime(2026, 12, dia, hora_utc, 0, tzinfo=UTC))

    assert _delay(conn, "nocturno") == esperado


def test_actualizar_delays_no_crea_viajes(conn: Conexion):
    """Given: un viaje conocido. When: llega otro desconocido. Then: solo se toca el conocido."""
    _insertar(conn, "conocido", "2026-12-21", "12:00", "14:00", 0)
    datos = [
        {"trip_id": "conocido", "delay_segundos": 60},
        {"trip_id": "desconocido", "delay_segundos": 60},
    ]

    fila = conn.execute("select actualizar_delays(%s)", (Jsonb(datos),)).fetchone()

    assert fila == (1,)
    assert conn.execute("select count(*) from circulaciones").fetchone() == (1,)


@pytest.mark.parametrize("rol", ["anon", "authenticated"])
@pytest.mark.parametrize("tabla", ["rutas", "circulaciones"])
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
        "select actualizar_delays('[]'::jsonb)",
        "select reiniciar_delays_ausentes('{}'::text[], now())",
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
