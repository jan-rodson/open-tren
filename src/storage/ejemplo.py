"""Datos de ejemplo, para probar el proyecto sin esperar a que la ingesta junte un histórico.

Son una semana real de Renfe con las fechas movidas semanas enteras: así cae en los últimos días, que
es lo que enseña la web, y cada día de la semana sigue siendo el que era. Como las fechas no son las
verdaderas, solo se cargan en una base que aún no tenga histórico.

Uso::

    make ejemplo

    # Rehacer los ficheros con la semana que empieza un día, si una migración cambia estas tablas:
    docker compose run --rm --user root -v ./supabase/ejemplo:/app/supabase/ejemplo:z \
        migrate python -m src.storage.ejemplo --guardar 2026-02-23
"""

import argparse
import logging
import lzma
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg import sql

from src.config import ZONA_HORARIA

logger = logging.getLogger(__name__)

RUTA_EJEMPLO: Path = Path(__file__).parent.parent.parent / "supabase" / "ejemplo"

Conexion = psycopg.Connection[tuple[object, ...]]

#: Columnas que se guardan de cada tabla, en el orden en que hay que cargarlas.
TABLAS: dict[str, tuple[str, ...]] = {
    "rutas": ("route_id", "tipo_servicio", "origen_nombre", "destino_nombre"),
    "paradas": ("parada_id", "nombre", "latitud", "longitud"),
    "circulaciones": (
        "codigo_tren",
        "fecha",
        "trip_id",
        "route_id",
        "hora_salida",
        "hora_llegada",
        "delay_segundos",
        "cancelado",
        "proxima_parada",
        "con_datos",
        "principal",
    ),
    "horarios": (
        "codigo_tren",
        "orden",
        "fecha",
        "parada_id",
        "llegada",
        "salida",
        "delay_segundos",
    ),
    "observaciones": ("codigo_tren", "fecha", "capturado_en", "parada_id", "delay_segundos"),
}
#: Columnas que se mueven al cargarlas.
FECHAS = {"fecha", "llegada", "salida", "capturado_en"}


def _columnas(tabla: str) -> sql.Composed:
    return sql.SQL(", ").join(map(sql.Identifier, TABLAS[tabla]))


def guardar_ejemplo(conn: Conexion, desde: date) -> None:
    """Guarda como ejemplo una semana de la base.

    Args:
        conn: Conexión a la base de la que se copia.
        desde: Primer día de la semana.
    """
    for tabla, columnas in TABLAS.items():
        filtro = sql.SQL("")
        if "fecha" in columnas:
            filtro = sql.SQL("where fecha between {} and {}").format(
                sql.Literal(desde), sql.Literal(desde + timedelta(days=6))
            )
        # Ordenadas, las filas parecidas quedan juntas y ocupan la mitad.
        consulta = sql.SQL("copy (select {} from {} {} order by 1, 2, 3) to stdout (format csv)")
        with (
            lzma.open(RUTA_EJEMPLO / f"{tabla}.csv.xz", "wb", preset=9) as fichero,
            conn.cursor().copy(
                consulta.format(_columnas(tabla), sql.Identifier(tabla), filtro)
            ) as filas,
        ):
            for bloque in filas:
                fichero.write(bloque)


def cargar_ejemplo(conn: Conexion, hoy: date) -> tuple[date, date]:
    """Carga la semana de ejemplo, acabada como muy tarde ayer.

    Args:
        conn: Conexión a la base con permisos de administrador, en modo `autocommit`.
        hoy: Día actual en Madrid.

    Returns:
        Primer y último día cargados.

    Raises:
        ValueError: Si la base ya tiene días anteriores a hoy.
    """
    if conn.execute("select 1 from circulaciones where fecha < %s limit 1", (hoy,)).fetchone():
        raise ValueError("la base ya tiene histórico y se mezclaría con fechas que no son reales")

    for tabla in TABLAS:
        temporal = sql.Identifier(f"ejemplo_{tabla}")
        conn.execute(
            sql.SQL("create temp table {} as select {} from {} limit 0").format(
                temporal, _columnas(tabla), sql.Identifier(tabla)
            )
        )
        with (
            lzma.open(RUTA_EJEMPLO / f"{tabla}.csv.xz", "rb") as fichero,
            conn.cursor().copy(
                sql.SQL("copy {} from stdin (format csv)").format(temporal)
            ) as filas,
        ):
            while bloque := fichero.read(1 << 20):
                filas.write(bloque)

    fila = conn.execute("select min(fecha), max(fecha) from ejemplo_circulaciones").fetchone()
    assert fila is not None
    primero, ultimo = fila
    assert isinstance(primero, date) and isinstance(ultimo, date)
    ayer = hoy - timedelta(days=1)
    movimiento = timedelta(days=(ayer - ultimo).days // 7 * 7)

    # Al sumar días se conserva la hora de Madrid, aunque por medio cambie la hora.
    conn.execute(sql.SQL("set time zone {}").format(sql.Literal(ZONA_HORARIA.key)))
    # La ingesta puede estar guardando las mismas rutas y paradas: van aparte para que apenas espere.
    with conn.transaction():
        conn.execute("lock table rutas, paradas in share row exclusive mode")
        _insertar(conn, "rutas", movimiento)
        _insertar(conn, "paradas", movimiento)
    with conn.transaction():
        _insertar(conn, "circulaciones", movimiento)
        _insertar(conn, "horarios", movimiento)
        _insertar(conn, "observaciones", movimiento)
    return primero + movimiento, ultimo + movimiento


def _insertar(conn: Conexion, tabla: str, movimiento: timedelta) -> None:
    """Pasa una tabla temporal a la definitiva, con las fechas movidas."""
    valores = [
        sql.SQL("{} + {}").format(sql.Identifier(columna), sql.Literal(movimiento))
        if columna in FECHAS
        else sql.Identifier(columna)
        for columna in TABLAS[tabla]
    ]
    conn.execute(
        sql.SQL("insert into {} ({}) select {} from {} on conflict do nothing").format(
            sql.Identifier(tabla),
            _columnas(tabla),
            sql.SQL(", ").join(valores),
            sql.Identifier(f"ejemplo_{tabla}"),
        )
    )


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada del comando.

    Returns:
        Código de salida: 0 si todo fue bien, 1 si la base ya tiene histórico, 2 si falta la URL.
    """
    parser = argparse.ArgumentParser(description="Carga los datos de ejemplo")
    parser.add_argument(
        "--guardar",
        type=date.fromisoformat,
        metavar="YYYY-MM-DD",
        help="Rehacer los ficheros con la semana de la base que empieza ese día",
    )
    args: argparse.Namespace = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")

    database_url = os.environ.get("DATABASE_URL", "")
    if not database_url:
        print("ERROR: falta la variable DATABASE_URL", file=sys.stderr)
        return 2

    with psycopg.connect(database_url, autocommit=True) as conn:
        if args.guardar:
            guardar_ejemplo(conn, args.guardar)
            logger.info("Semana del %s guardada en %s", args.guardar, RUTA_EJEMPLO)
            return 0
        try:
            primero, ultimo = cargar_ejemplo(conn, datetime.now(ZONA_HORARIA).date())
        except ValueError as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
    logger.info("Cargados datos de ejemplo del %s al %s", primero, ultimo)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
