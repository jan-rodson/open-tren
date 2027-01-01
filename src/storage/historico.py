"""Histórico publicado en las releases de GitHub: la copia de los datos fuera de Railway (ADR-022).

Cada día de servicio es un archivo con un CSV por tabla, leído de la API pública. Se publica una
vez, cuando ha terminado, y no se vuelve a tocar: una base dañada no puede estropear lo ya guardado.

Uso::

    make historico    # carga en la base los días publicados que le falten

    # Lo que hace cada día `.github/workflows/copia.yml`: guardar en una carpeta los que falten.
    API_URL=http://localhost:8080/rest/v1 python -m src.storage.historico --guardar copia
"""

import argparse
import io
import logging
import os
import sys
import tarfile
from collections.abc import Collection, Mapping
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import psycopg
from psycopg import sql

from src.config import FILAS_POR_PAGINA, GTFS_RT_URL, GTFS_STATIC_URL, ZONA_HORARIA
from src.descargas import descargar
from src.processors.gtfs_rt import ADELANTO_IMPOSIBLE

logger = logging.getLogger(__name__)

Conexion = psycopg.Connection[tuple[object, ...]]

#: Un día publicado: `2026-12-23.tar.xz`.
EXTENSION = ".tar.xz"

#: Qué se guarda de cada tabla en un día, en el orden en que hay que cargarlas. Falta `posiciones`,
#: que solo tiene dónde está cada tren ahora.
TABLAS = {
    "rutas": "order=route_id",
    "paradas": "order=parada_id",
    "circulaciones": "fecha=eq.{dia}&order=codigo_tren",
    "horarios": "fecha=eq.{dia}&order=codigo_tren,orden",
    "observaciones": "fecha=eq.{dia}&order=codigo_tren,capturado_en",
}

LEEME = """Open Tren — Día de servicio {dia} (Europe/Madrid)

Origen de los datos: Renfe Operadora
Horarios: {horarios}
Actualizaciones de viaje: {viajes}
Licencia: CC BY 4.0 — https://creativecommons.org/licenses/by/4.0/deed.es
Condiciones de reutilización: https://data.renfe.com/legal

Open Tren es un proyecto independiente. Los datos pueden contener errores.
Open Tren cruza los horarios con el retraso anunciado por Renfe, agrupa números
del mismo tren y estima el retraso en paradas entre dos observaciones.
`capturado_en` es la hora de captura de Open Tren. Estos CSV no conservan
la cabecera de actualización del fichero original de Renfe.

Para contar trenes una sola vez, usa las circulaciones sin `principal`.
Para medir la puntualidad, usa los trenes que ya han llegado con `con_datos`
verdadero y `cancelado` falso. Si `con_datos` es falso, un retraso de 0
significa desconocido. Una tabla de observaciones sin filas indica que no se
registró ningún retraso para este día.

Campos, reglas y cambios en la cobertura:
https://github.com/jan-rodson/open-tren/blob/main/frontend/public/metodologia.md
"""


def dias_publicados(repo: str, token: str = "") -> dict[date, str]:
    """Dirección de descarga de cada día publicado.

    Args:
        repo: Repositorio de GitHub, `propietario/nombre`.
        token: Credencial de GitHub. No hace falta, pero sin ella hay menos consultas por hora.

    Raises:
        httpx.HTTPError: Si no se pueden leer las releases.
    """
    # atajo: 100 releases, una por mes; en 2035 habrá que pedir la segunda página.
    respuesta = descargar(
        f"https://api.github.com/repos/{repo}/releases?per_page=100",
        cabeceras={"Authorization": f"Bearer {token}"} if token else None,
    )
    return {
        date.fromisoformat(archivo["name"].removesuffix(EXTENSION)): archivo["browser_download_url"]
        for release in respuesta.json()
        if release["tag_name"].startswith("datos-")
        for archivo in release["assets"]
        # Una subida cortada deja un archivo inservible en otro estado.
        if archivo["name"].endswith(EXTENSION) and archivo["state"] == "uploaded"
    }


def leer_csv(consulta: str) -> bytes:
    """Lee entera una consulta a la API pública, página a página.

    Args:
        consulta: Dirección completa con al menos un parámetro. Debe llevar un orden único: si no,
            las páginas podrían repetir filas y saltarse otras.

    Returns:
        Las filas en CSV, con los nombres de las columnas en la primera línea; vacío si no hay.

    Raises:
        httpx.HTTPError: Si no se puede leer la API.
        ValueError: Si las filas cambian mientras se leen.
    """
    lineas: list[bytes] = []
    leidas, total = 0, None
    while total is None or leidas < total:
        # atajo: sin índice por fecha, cada página recorre la tabla: 0,4 s con un año de datos.
        # Si la base corta la consulta, basta `create index … using brin (fecha)`.
        respuesta = descargar(
            f"{consulta}&limit={FILAS_POR_PAGINA}&offset={leidas}",
            cabeceras={"Accept": "text/csv", "Prefer": "count=exact"},
        )
        # `0-999/1545`, o `*/0` si no hay filas.
        rango, _, cuantas = respuesta.headers["Content-Range"].partition("/")
        if total is not None and int(cuantas) != total:
            raise ValueError(f"los datos han cambiado mientras se leían: {consulta}")
        total = int(cuantas)
        if total == 0:
            return b""
        leidas = int(rango.partition("-")[2]) + 1
        columnas, _, filas = respuesta.content.partition(b"\n")
        lineas += [filas] if lineas else [columnas, filas]
    return b"\n".join(lineas) + b"\n"


def guardar_pendientes(
    api: str, publicados: Collection[date], carpeta: Path, ahora: datetime
) -> int:
    """Guarda en `carpeta/<mes>/<día>.tar.xz` los días terminados que no están publicados.

    Si la recogida está parada no guarda nada: al volver rellena sus huecos (ADR-015), y el último
    día se publicaría sin ellos. De madrugada tampoco: aún pueden llegar trenes de la víspera.

    Args:
        api: Dirección de la API pública, sin barra final.
        publicados: Días que ya están en las releases.
        carpeta: Dónde se dejan.
        ahora: Instante actual, con zona horaria.

    Returns:
        Número de días guardados.

    Raises:
        httpx.HTTPError: Si no se puede leer la API.
        ValueError: Si la recogida está parada o a un día le falta una tabla.
    """
    en_madrid = ahora.astimezone(ZONA_HORARIA)
    if en_madrid.hour < 8:
        logger.info("Es de madrugada: se copiará por la mañana")
        return 0

    hace_una_hora = f"{(ahora - timedelta(hours=1)).astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"
    # Las observaciones solo cambian cuando Renfe informa de un retraso nuevo.
    recientes = descargar(
        f"{api}/posiciones?select=vehiculo_id&capturado_en=gte.{hace_una_hora}&limit=1"
    )
    if not recientes.json():
        raise ValueError("no hay posiciones recogidas en la última hora")

    ayer = en_madrid.date() - timedelta(days=1)
    filas = leer_csv(
        f"{api}/rpc/cobertura?p_desde=2026-01-01&p_hasta={ayer}&select=fecha&order=fecha"
    )
    dias = [date.fromisoformat(fila) for fila in filas.decode().split()[1:]]
    if ayer not in dias:
        raise ValueError(f"no hay datos de ayer, {ayer}")

    pendientes = [dia for dia in dias if dia not in publicados]
    for dia in pendientes:
        ruta = carpeta / f"{dia:%Y-%m}" / f"{dia}{EXTENSION}"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(ruta, "w:xz") as archivo:
            for tabla, consulta in TABLAS.items():
                contenido = leer_csv(f"{api}/{tabla}?{consulta.format(dia=dia)}")
                if not contenido:
                    if tabla != "observaciones":
                        raise ValueError(f"no hay {tabla} del {dia}")
                    contenido = b"codigo_tren,fecha,capturado_en,parada_id,delay_segundos\n"
                ficha = tarfile.TarInfo(f"{tabla}.csv")
                ficha.size = len(contenido)
                archivo.addfile(ficha, io.BytesIO(contenido))
            aviso = LEEME.format(dia=dia, horarios=GTFS_STATIC_URL, viajes=GTFS_RT_URL).encode()
            ficha = tarfile.TarInfo("LEEME.txt")
            ficha.size = len(aviso)
            archivo.addfile(ficha, io.BytesIO(aviso))
        logger.info("Guardado %s: %d KB", dia, ruta.stat().st_size // 1024)
    return len(pendientes)


def cargar_pendientes(publicados: Mapping[date, str], conn: Conexion) -> int:
    """Carga los días publicados de los que la base no tiene ningún tren.

    Args:
        publicados: Dirección de cada día en las releases.
        conn: Conexión a la base con permisos de administrador, en modo `autocommit`.

    Returns:
        Número de días cargados.

    Raises:
        httpx.HTTPError: Si no se puede descargar un día.
    """
    cargados = 0
    # Del más reciente al más antiguo: valen los últimos nombres de cada ruta y parada.
    for dia, url in sorted(publicados.items(), reverse=True):
        if conn.execute("select 1 from circulaciones where fecha = %s limit 1", (dia,)).fetchone():
            continue
        cargar_dia(conn, dia, descargar(url).content)
        logger.info("Cargado %s", dia)
        cargados += 1
    return cargados


def cargar_dia(conn: Conexion, dia: date, contenido: bytes) -> None:
    """Carga un día en una sola transacción: o entra entero o no entra.

    Los retrasos de cada tren y de cada parada se vuelven a calcular: los del archivo siguen las
    reglas de cuando se publicó.

    Args:
        conn: Conexión a la base con permisos de administrador.
        dia: Día de servicio.
        contenido: Archivo creado por `guardar_pendientes`.
    """
    with tarfile.open(fileobj=io.BytesIO(contenido), mode="r:xz") as archivo, conn.transaction():
        for tabla in TABLAS:
            fichero = archivo.extractfile(f"{tabla}.csv")
            assert fichero is not None
            nombres = fichero.readline().decode().strip().split(",")
            destino, temporal = sql.Identifier(tabla), sql.Identifier(f"historico_{tabla}")
            # Un archivo antiguo se carga aunque la tabla haya ganado o perdido columnas.
            cabecera = conn.execute(sql.SQL("select * from {} limit 0").format(destino)).description
            actuales = {columna.name for columna in cabecera or ()}
            columnas = sql.SQL(", ").join(sql.Identifier(n) for n in nombres if n in actuales)
            conn.execute(
                sql.SQL("create temp table {} as select {} from {} limit 0").format(
                    temporal, columnas, destino
                )
            )
            for nombre in set(nombres) - actuales:
                conn.execute(
                    sql.SQL("alter table {} add {} text").format(temporal, sql.Identifier(nombre))
                )
            todas = sql.SQL(", ").join(map(sql.Identifier, nombres))
            with conn.cursor().copy(
                sql.SQL("copy {} ({}) from stdin (format csv)").format(temporal, todas)
            ) as filas:
                filas.write(fichero.read())
            conn.execute(
                sql.SQL("insert into {} ({}) select {} from {} on conflict do nothing").format(
                    destino, columnas, columnas, temporal
                )
            )
            conn.execute(sql.SQL("drop table {}").format(temporal))
        conn.execute(
            "delete from observaciones where fecha = %s and delay_segundos <= %s",
            (dia, ADELANTO_IMPOSIBLE),
        )
        conn.execute("select calcular_retrasos(%s)", (dia,))


def main() -> None:
    """Guarda los días pendientes en una carpeta o, sin ella, carga los que falten en la base."""
    parser = argparse.ArgumentParser(description="Guarda o carga el histórico publicado en GitHub")
    parser.add_argument(
        "--guardar",
        type=Path,
        metavar="CARPETA",
        help="Guardar ahí los días sin publicar, en lugar de cargar los publicados en la base",
    )
    carpeta: Path | None = parser.parse_args().guardar
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    repo = os.environ.get("GITHUB_REPOSITORY", "jan-rodson/open-tren")
    try:
        publicados = dias_publicados(repo, os.environ.get("GITHUB_TOKEN", ""))
        if carpeta:
            api = os.environ["API_URL"].rstrip("/")
            dias = guardar_pendientes(api, publicados, carpeta, datetime.now(UTC))
            logger.info("Días guardados en %s: %d", carpeta, dias)
        else:
            with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
                logger.info("Días cargados: %d", cargar_pendientes(publicados, conn))
    except (httpx.HTTPError, ValueError, psycopg.Error) as error:
        sys.exit(f"ERROR: {error}")


if __name__ == "__main__":
    main()
