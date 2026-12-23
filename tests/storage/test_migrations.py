"""Tests de la aplicación de migraciones."""

from pathlib import Path

import psycopg
import pytest

from src.storage.migrations import aplicar_migraciones, listar_migraciones


def _escribir(directorio: Path, **migraciones: str) -> Path:
    for nombre, contenido in migraciones.items():
        (directorio / f"{nombre.removeprefix('v')}.sql").write_text(contenido, encoding="utf-8")
    return directorio


def test_listar_migraciones_ordena_por_version(tmp_path: Path):
    """Given: dos ficheros. When: se listan. Then: van por versión con su ruta."""
    _escribir(tmp_path, v20260201000000_indices="", v20260101000000_init="")

    assert listar_migraciones(tmp_path) == [
        ("20260101000000", tmp_path / "20260101000000_init.sql"),
        ("20260201000000", tmp_path / "20260201000000_indices.sql"),
    ]


def test_listar_migraciones_directorio_vacio_lanza_error(tmp_path: Path):
    """Given: un directorio sin .sql. When: se listan. Then: FileNotFoundError."""
    with pytest.raises(FileNotFoundError, match="No hay migraciones"):
        listar_migraciones(tmp_path)


def test_listar_migraciones_version_duplicada_lanza_error(tmp_path: Path):
    """Given: dos ficheros con la misma versión. When: se listan. Then: ValueError."""
    _escribir(tmp_path, v20260101000000_a="", v20260101000000_b="")

    with pytest.raises(ValueError, match="versión duplicada"):
        listar_migraciones(tmp_path)


def test_una_migracion_que_falla_no_se_queda_a_medias(url_base: str, tmp_path: Path):
    """Given: dos migraciones y la segunda falla. When: se aplican. Then: solo queda la primera."""
    _escribir(
        tmp_path,
        v30000101000000_buena="create table public.prueba_buena ();",
        v30000102000000_mala="create table public.prueba_mala (); select 1 / 0;",
    )
    with psycopg.connect(url_base, autocommit=True) as conn:
        try:
            with pytest.raises(psycopg.errors.DivisionByZero):
                aplicar_migraciones(url_base, tmp_path)

            tablas = conn.execute(
                "select to_regclass('public.prueba_buena'), to_regclass('public.prueba_mala')"
            ).fetchone()
            assert tablas == ("prueba_buena", None)

            _escribir(tmp_path, v30000102000000_mala="create table public.prueba_mala ();")
            assert aplicar_migraciones(url_base, tmp_path) == ["30000102000000"]
        finally:
            conn.execute("drop table if exists public.prueba_buena, public.prueba_mala")
            conn.execute("delete from supabase_migrations.schema_migrations where version > '3'")
