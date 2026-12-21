"""Aplica las migraciones de `supabase/migrations` a la base de datos.

Registra cada migración aplicada en `supabase_migrations.schema_migrations`, la misma
tabla que usa el CLI de Supabase, de modo que ambas herramientas sean compatibles.

Uso::

    python -m src.storage.migrations            # usa DATABASE_URL del entorno
    python -m src.storage.migrations --database-url postgresql://...
"""

import argparse
import logging
import os
import sys
from pathlib import Path
from typing import LiteralString, cast

import psycopg
from psycopg import sql

logger = logging.getLogger(__name__)

RUTA_MIGRACIONES: Path = Path(__file__).parent.parent.parent / "supabase" / "migrations"

SQL_TABLA_MIGRACIONES = """
create schema if not exists supabase_migrations;
create table if not exists supabase_migrations.schema_migrations (
    version    text primary key,
    name       text,
    statements text[]
);
"""


def listar_migraciones(directorio: Path = RUTA_MIGRACIONES) -> list[tuple[str, Path]]:
    """Lista las migraciones de un directorio, ordenadas por versión.

    La versión es el prefijo numérico del nombre del archivo (por ejemplo,
    `20261221120000` en `20261221120000_init.sql`).

    Args:
        directorio: Directorio con los archivos `.sql`.

    Returns:
        Lista de tuplas `(version, ruta)`.

    Raises:
        FileNotFoundError: Si el directorio no existe o no hay migraciones.
    """
    rutas = sorted(directorio.glob("*.sql"))
    if not rutas:
        raise FileNotFoundError(f"No hay migraciones en {directorio}")

    versiones = [ruta.name.split("_", 1)[0] for ruta in rutas]
    if len(set(versiones)) != len(versiones):
        raise ValueError(f"Migraciones con versión duplicada en {directorio}")
    return list(zip(versiones, rutas, strict=True))


def aplicar_migraciones(database_url: str, directorio: Path = RUTA_MIGRACIONES) -> list[str]:
    """Aplica las migraciones que aún no están en la base.

    Cada migración se ejecuta en su propia transacción, junto con el registro de que se
    aplicó. Al terminar, pide a PostgREST que recargue su caché de esquema.

    Args:
        database_url: URL de conexión PostgreSQL con permisos de administrador.
        directorio: Directorio con los archivos `.sql`.

    Returns:
        Versiones aplicadas en esta llamada (vacío si ya estaba todo al día).
    """
    migraciones = listar_migraciones(directorio)
    aplicadas: list[str] = []

    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute(sql.SQL(SQL_TABLA_MIGRACIONES))

        registradas = {
            fila[0]
            for fila in conn.execute(
                "select version from supabase_migrations.schema_migrations"
            ).fetchall()
        }

        for version, ruta in migraciones:
            if version in registradas:
                continue

            contenido = ruta.read_text(encoding="utf-8")
            with conn.transaction():
                # El SQL viene de un fichero del repo, no del usuario: se marca como literal.
                conn.execute(sql.SQL(cast(LiteralString, contenido)))
                conn.execute(
                    "insert into supabase_migrations.schema_migrations (version, name, statements)"
                    " values (%s, %s, %s)",
                    (version, ruta.stem, [contenido]),
                )
            logger.info("Migración aplicada: %s", ruta.name)
            aplicadas.append(version)

        if aplicadas:
            conn.execute("notify pgrst, 'reload schema'")

    if not aplicadas:
        logger.info("Base de datos al día: no hay migraciones pendientes")
    return aplicadas


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada del comando.

    Returns:
        Código de salida: 0 si todo fue bien, 2 si falta la URL de conexión.
    """
    parser = argparse.ArgumentParser(description="Aplica las migraciones de Supabase")
    parser.add_argument(
        "--database-url",
        default=None,
        help="URL de conexión PostgreSQL (por defecto, DATABASE_URL del entorno)",
    )
    args: argparse.Namespace = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

    database_url = args.database_url or os.environ.get("DATABASE_URL", "")
    if not database_url:
        print("ERROR: falta --database-url o la variable DATABASE_URL", file=sys.stderr)
        return 2

    aplicar_migraciones(database_url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
