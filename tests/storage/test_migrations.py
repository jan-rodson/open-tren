"""Tests del aplicador de migraciones, con una conexión falsa (sin base de datos)."""

from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from src.storage import migrations as modulo


class ConexionFalsa:
    """Registra las sentencias que le llegan y responde a la consulta de versiones."""

    def __init__(self, registradas: set[str] | None = None) -> None:
        self.registradas = registradas or set()
        self.sentencias: list[tuple[str, tuple[Any, ...]]] = []
        self.transactions = 0

    def execute(self, consulta: Any, params: tuple[Any, ...] = ()) -> "ConexionFalsa":
        """Registra la sentencia; devuelve `self` para encadenar `fetchall`."""
        # El SQL de las migraciones llega envuelto en psycopg.sql.SQL: se desenvuelve.
        texto = (getattr(consulta, "_obj", None) or str(consulta)).strip()
        self.sentencias.append((texto, params))
        if texto.startswith("select version"):
            self.filas = [(v,) for v in sorted(self.registradas)]
        return self

    def fetchall(self) -> list[tuple[Any, ...]]:
        """Filas de la última consulta."""
        return getattr(self, "filas", [])

    @contextmanager
    def transaction(self):
        """Imita el contexto de transacción de psycopg."""
        self.transactions += 1
        yield

    def __enter__(self) -> "ConexionFalsa":
        return self

    def __exit__(self, *_exc: Any) -> None:
        return None


def _escribir(directorio: Path, *nombres: str) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    for nombre in nombres:
        (directorio / nombre).write_text("select 1;\n", encoding="utf-8")
    return directorio


@pytest.fixture
def migraciones(tmp_path: Path) -> Path:
    """Directorio con dos migraciones pendientes."""
    return _escribir(
        tmp_path / "migrations", "20260101000000_init.sql", "20260201000000_indices.sql"
    )


def _conectar(
    monkeypatch: pytest.MonkeyPatch, registradas: set[str] | None = None
) -> ConexionFalsa:
    conexion = ConexionFalsa(registradas)

    def connect(*_args: object, **_kwargs: object) -> ConexionFalsa:
        return conexion

    monkeypatch.setattr(modulo.psycopg, "connect", connect)
    return conexion


# region listar_migraciones


def test_listar_migraciones_ordena_por_version(migraciones: Path):
    """Given: dos ficheros. When: se listan. Then: van por versión con su ruta."""
    listar = modulo.listar_migraciones(migraciones)

    assert [v for v, _ in listar] == ["20260101000000", "20260201000000"]
    assert listar[1][1].name == "20260201000000_indices.sql"


def test_listar_migraciones_directorio_vacio_lanza_error(tmp_path: Path):
    """Given: un directorio sin .sql. When: se listan. Then: FileNotFoundError."""
    (tmp_path / "vacio").mkdir()

    with pytest.raises(FileNotFoundError, match="No hay migraciones"):
        modulo.listar_migraciones(tmp_path / "vacio")


def test_listar_migraciones_version_duplicada_lanza_error(tmp_path: Path):
    """Given: dos ficheros con la misma versión. When: se listan. Then: ValueError."""
    directorio = _escribir(tmp_path, "20260101000000_a.sql", "20260101000000_b.sql")

    with pytest.raises(ValueError, match="versión duplicada"):
        modulo.listar_migraciones(directorio)


def test_listar_migraciones_del_repo():
    """Given: el directorio real del repo. When: se listan. Then: hay una migración init."""
    (version, ruta), *_ = modulo.listar_migraciones()

    assert version == "20261221120000"
    assert ruta.name == "20261221120000_init.sql"


# endregion

# region aplicar_migraciones


def test_aplicar_migraciones_base_vacia_aplica_todo(
    monkeypatch: pytest.MonkeyPatch, migraciones: Path
):
    """Given: una base sin migraciones. When: se aplican. Then: las dos, en orden y registradas."""
    conexion = _conectar(monkeypatch)

    aplicadas = modulo.aplicar_migraciones("postgresql://x", migraciones)

    assert aplicadas == ["20260101000000", "20260201000000"]
    inserts = [p for q, p in conexion.sentencias if q.startswith("insert into")]
    assert [p[0] for p in inserts] == aplicadas
    assert [p[1] for p in inserts] == ["20260101000000_init", "20260201000000_indices"]
    assert conexion.transactions == 2
    assert any(q.startswith("notify pgrst") for q, _ in conexion.sentencias)


def test_aplicar_migraciones_salta_las_registradas(
    monkeypatch: pytest.MonkeyPatch, migraciones: Path
):
    """Given: la primera ya aplicada. When: se aplican. Then: solo va la segunda."""
    conexion = _conectar(monkeypatch, registradas={"20260101000000"})

    aplicadas = modulo.aplicar_migraciones("postgresql://x", migraciones)

    assert aplicadas == ["20260201000000"]
    assert [q for q, _ in conexion.sentencias].count("select 1;") == 1


def test_aplicar_migraciones_todo_al_dia_no_notifica(
    monkeypatch: pytest.MonkeyPatch, migraciones: Path
):
    """Given: todas aplicadas. When: se aplican. Then: nada y sin notify."""
    conexion = _conectar(monkeypatch, registradas={"20260101000000", "20260201000000"})

    assert modulo.aplicar_migraciones("postgresql://x", migraciones) == []
    assert not any(q.startswith("notify") for q, _ in conexion.sentencias)


def test_aplicar_migraciones_crea_el_registro(monkeypatch: pytest.MonkeyPatch, migraciones: Path):
    """Given: cualquier base. When: se aplican. Then: se crea la tabla de migraciones."""
    conexion = _conectar(monkeypatch)

    modulo.aplicar_migraciones("postgresql://x", migraciones)

    assert "create schema if not exists supabase_migrations" in conexion.sentencias[0][0]


# endregion

# region main


def _registrar_en(recibidas: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Sustituye aplicar_migraciones por otra que solo apunta la URL que recibe."""

    def aplicar(url: str) -> list[str]:
        recibidas.append(url)
        return []

    monkeypatch.setattr(modulo, "aplicar_migraciones", aplicar)


def test_main_sin_url_devuelve_dos(capsys: pytest.CaptureFixture[str]):
    """Given: sin DATABASE_URL ni --database-url. When: se ejecuta. Then: código 2."""
    assert modulo.main([]) == 2
    assert "DATABASE_URL" in capsys.readouterr().err


def test_main_con_url_aplica(monkeypatch: pytest.MonkeyPatch):
    """Given: --database-url. When: se ejecuta. Then: llama a aplicar_migraciones."""
    recibidas: list[str] = []
    _registrar_en(recibidas, monkeypatch)

    assert modulo.main(["--database-url", "postgresql://x"]) == 0
    assert recibidas == ["postgresql://x"]


def test_main_usa_variable_de_entorno(monkeypatch: pytest.MonkeyPatch):
    """Given: DATABASE_URL en el entorno y sin argumentos. When: se ejecuta. Then: la usa."""
    recibidas: list[str] = []
    monkeypatch.setenv("DATABASE_URL", "postgresql://env")
    _registrar_en(recibidas, monkeypatch)

    assert modulo.main([]) == 0
    assert recibidas == ["postgresql://env"]
