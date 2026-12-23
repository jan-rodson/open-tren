"""Base de datos temporal para los tests que necesitan un PostgreSQL real.

Usa `TEST_DATABASE_URL`, con un usuario que pueda crear bases y roles; sin ella esos tests se
omiten. Cada ejecución crea su propia base y la borra al terminar.
"""

import os
from collections.abc import Iterator
from uuid import uuid4

import psycopg
import pytest
from psycopg import conninfo, sql

from src.storage.migrations import aplicar_migraciones

URL_ADMIN = os.environ.get("TEST_DATABASE_URL", "")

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


@pytest.fixture(scope="session")
def url_base() -> Iterator[str]:
    """Base de datos temporal con las migraciones aplicadas."""
    if not URL_ADMIN:
        pytest.skip("requiere TEST_DATABASE_URL")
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
