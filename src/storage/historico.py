"""Histórico publicado en las releases de GitHub: la copia de los datos fuera de Railway (ADR-022).

Cada día de servicio es un archivo con un CSV por tabla, leído de la API pública. Se publica una vez,
cuando ha terminado, y no se vuelve a tocar: una base dañada no puede estropear lo ya guardado.

Uso::

    make historico    # carga en la base los días publicados que le falten

    # Lo que hace cada día `.github/workflows/copia.yml`: guardar en una carpeta los que falten.
    API_URL=http://localhost:8080/rest/v1 python -m src.storage.historico --guardar copia
"""

import argparse
import asyncio
import io
import logging
import os
import sys
import tarfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg import sql

from src.config import DEFAULT_USER_AGENT, ZONA_HORARIA
from src.fetchers.base import FetcherError
from src.fetchers.historico import EXTENSION, HistoricoFetcher

logger = logging.getLogger(__name__)

Conexion = psycopg.Connection[tuple[object, ...]]

#: Qué se guarda de cada tabla en un día, en el orden en que hay que cargarlas. Falta `posiciones`, que
#: solo tiene dónde está cada tren ahora.
TABLAS: dict[str, str] = {
    "rutas": "order=route_id",
    "paradas": "order=parada_id",
    "circulaciones": "fecha=eq.{dia}&order=codigo_tren",
    "horarios": "fecha=eq.{dia}&order=codigo_tren,orden",
    "observaciones": "fecha=eq.{dia}&order=codigo_tren,capturado_en",
}


async def guardar_pendientes(
    fetcher: HistoricoFetcher, api: str, carpeta: Path, ahora: datetime
) -> int:
    """Guarda en `carpeta/<mes>/<día>.tar.xz` los días terminados que no están publicados.

    Si la recogida está parada no guarda nada: al volver rellena sus huecos (ADR-015), y el último día
    se publicaría sin ellos.

    Args:
        fetcher: Acceso a la API pública y a las releases.
        api: Dirección de la API pública, sin barra final.
        carpeta: Dónde se dejan.
        ahora: Instante actual, con zona horaria.

    Returns:
        Número de días guardados.

    Raises:
        FetcherError: Si no se puede leer la API o las releases.
        ValueError: Si la recogida está parada o a un día le falta una tabla.
    """
    hace_una_hora = f"{(ahora - timedelta(hours=1)).astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"
    if not await fetcher.leer_csv(
        f"{api}/observaciones?select=codigo_tren&capturado_en=gte.{hace_una_hora}"
        + "&order=codigo_tren,capturado_en"
    ):
        raise ValueError("la recogida está parada: no hay datos de la última hora")

    ayer = ahora.astimezone(ZONA_HORARIA).date() - timedelta(days=1)
    filas = await fetcher.leer_csv(
        f"{api}/rpc/cobertura?p_desde=2026-01-01&p_hasta={ayer}"
        + "&select=fecha&con_datos=gt.0&order=fecha"
    )
    con_datos = [date.fromisoformat(fila) for fila in filas.decode().split()[1:]]
    if ayer not in con_datos:
        raise ValueError(f"no hay datos de ayer, {ayer}")

    publicados = await fetcher.publicados()
    pendientes = [dia for dia in con_datos if dia not in publicados]
    for dia in pendientes:
        ruta = carpeta / f"{dia:%Y-%m}" / f"{dia}{EXTENSION}"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(ruta, "w:xz") as archivo:
            for tabla, consulta in TABLAS.items():
                contenido = await fetcher.leer_csv(f"{api}/{tabla}?{consulta.format(dia=dia)}")
                if not contenido:
                    raise ValueError(f"no hay {tabla} del {dia}")
                ficha = tarfile.TarInfo(f"{tabla}.csv")
                ficha.size = len(contenido)
                archivo.addfile(ficha, io.BytesIO(contenido))
        logger.info("Guardado %s: %d KB", dia, ruta.stat().st_size // 1024)
    return len(pendientes)


async def cargar_pendientes(fetcher: HistoricoFetcher, conn: Conexion) -> int:
    """Carga los días publicados de los que la base no tiene ningún tren.

    Args:
        fetcher: Acceso a las releases.
        conn: Conexión a la base con permisos de administrador, en modo `autocommit`.

    Returns:
        Número de días cargados.

    Raises:
        FetcherError: Si no se pueden leer las releases.
    """
    cargados = 0
    # Del más reciente al más antiguo: valen los últimos nombres de cada ruta y parada.
    for dia, url in sorted((await fetcher.publicados()).items(), reverse=True):
        if conn.execute("select 1 from circulaciones where fecha = %s limit 1", (dia,)).fetchone():
            continue
        cargar_dia(conn, await fetcher.descargar(url))
        logger.info("Cargado %s", dia)
        cargados += 1
    return cargados


def cargar_dia(conn: Conexion, contenido: bytes) -> None:
    """Carga un día en una sola transacción: o entra entero o no entra.

    Args:
        conn: Conexión a la base con permisos de administrador.
        contenido: Archivo creado por `guardar_pendientes`.
    """
    with tarfile.open(fileobj=io.BytesIO(contenido), mode="r:xz") as archivo, conn.transaction():
        for tabla in TABLAS:
            fichero = archivo.extractfile(f"{tabla}.csv")
            assert fichero is not None
            # Con las columnas del archivo, uno antiguo se carga aunque la tabla tenga ya otras nuevas.
            nombres = fichero.readline().decode().strip().split(",")
            columnas = sql.SQL(", ").join(map(sql.Identifier, nombres))
            destino, temporal = sql.Identifier(tabla), sql.Identifier(f"historico_{tabla}")
            conn.execute(
                sql.SQL("create temp table {} as select {} from {} limit 0").format(
                    temporal, columnas, destino
                )
            )
            with conn.cursor().copy(
                sql.SQL("copy {} from stdin (format csv)").format(temporal)
            ) as filas:
                filas.write(fichero.read())
            conn.execute(
                sql.SQL("insert into {} ({}) select {} from {} on conflict do nothing").format(
                    destino, columnas, columnas, temporal
                )
            )
            conn.execute(sql.SQL("drop table {}").format(temporal))


async def _ejecutar(carpeta: Path | None) -> None:
    """Guarda los días pendientes en una carpeta o, sin ella, carga los que falten en la base."""
    repo = os.environ.get("GITHUB_REPOSITORY", "jan-rodson/open-tren")
    token = os.environ.get("GITHUB_TOKEN", "")
    async with HistoricoFetcher(DEFAULT_USER_AGENT, repo, token) as fetcher:
        if carpeta:
            api = os.environ["API_URL"].rstrip("/")
            dias = await guardar_pendientes(fetcher, api, carpeta, datetime.now(UTC))
            logger.info("Días guardados en %s: %d", carpeta, dias)
        else:
            with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
                logger.info("Días cargados: %d", await cargar_pendientes(fetcher, conn))


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada del comando.

    Returns:
        Código de salida: 0 si todo fue bien, 1 si algo falla, 2 si falta una variable de entorno.
    """
    parser = argparse.ArgumentParser(description="Guarda o carga el histórico publicado en GitHub")
    parser.add_argument(
        "--guardar",
        type=Path,
        metavar="CARPETA",
        help="Guardar ahí los días sin publicar, en lugar de cargar los publicados en la base",
    )
    args: argparse.Namespace = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    variable = "API_URL" if args.guardar else "DATABASE_URL"
    if not os.environ.get(variable):
        print(f"ERROR: falta la variable {variable}", file=sys.stderr)
        return 2
    try:
        asyncio.run(_ejecutar(args.guardar))
    except (FetcherError, ValueError, psycopg.Error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
