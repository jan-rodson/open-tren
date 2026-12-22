"""Genera `frontend/public/trazados.json`: el recorrido por las vías entre paradas consecutivas.

Hay que volver a ejecutarlo cuando Renfe estrene líneas o paradas; mientras tanto, el mapa une con
una recta los pares que falten. Necesita el extracto de OpenStreetMap de España (1,5 GB) y la
librería `osmium`, que no es una dependencia del proyecto:

    curl -L -o data/osm/spain-latest.osm.pbf \
        https://download.geofabrik.de/europe/spain-latest.osm.pbf
    uv run --with osmium python scripts/generar_trazados.py

Los datos son © colaboradores de OpenStreetMap, con licencia ODbL.
"""

import argparse
import json
import logging
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

from src.config import BASE_DIR, DATA_DIR, GTFS_DIR
from src.pipeline.gtfs_estatico import DIRECTORIO_EXTRACCION
from src.processors.gtfs_static import GtfsStaticLoader
from src.processors.trazados import (
    Punto,
    RedFerroviaria,
    Via,
    clave_tramo,
    codificar_polilinea,
    distancia_m,
    simplificar,
)

logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

#: Van por alta velocidad AVE, AVLO, AVANT… y cualquier tren cuya velocidad media programada, en
#: línea recta, supere esta.
KMH_ALTA_VELOCIDAD = 130
PREFIJO_ALTA_VELOCIDAD = "AV"


def leer_vias(pbf: Path) -> RedFerroviaria:
    """Lee las vías en servicio de un extracto de OpenStreetMap."""
    import osmium  # pyright: ignore[reportMissingImports]

    vias: list[Via] = []
    for way in osmium.FileProcessor(str(pbf), osmium.osm.WAY).with_filter(
        osmium.filter.KeyFilter("railway")
    ):
        if way.tags["railway"] not in ("rail", "narrow_gauge") or len(way.nodes) < 2:
            continue
        vias.append(
            Via(
                nodos=tuple(n.ref for n in way.nodes),
                alta_velocidad=way.tags.get("highspeed") == "yes",
                servicio="service" in way.tags or way.tags.get("usage") == "industrial",
            )
        )

    necesarios = {nodo for via in vias for nodo in via.nodos}
    coordenadas: dict[int, Punto] = {
        nodo.id: (nodo.lat, nodo.lon)
        for nodo in osmium.FileProcessor(str(pbf), osmium.osm.NODE).with_filter(
            osmium.filter.IdFilter(necesarios)
        )
    }
    # Un extracto regional puede cortar una vía en la frontera.
    vias = [via for via in vias if all(nodo in coordenadas for nodo in via.nodos)]
    logger.info("%d vías y %d nodos", len(vias), len(coordenadas))
    return RedFerroviaria(coordenadas, vias)


def main() -> None:
    """Función principal."""
    parser = argparse.ArgumentParser(description="Genera el trazado de las vías para el mapa")
    parser.add_argument("--pbf", type=Path, default=DATA_DIR / "osm" / "spain-latest.osm.pbf")
    parser.add_argument(
        "--gtfs",
        type=Path,
        nargs="+",
        default=[GTFS_DIR / DIRECTORIO_EXTRACCION],
        help="Uno o varios GTFS (directorio o ZIP); se unen los pares de paradas de todos",
    )
    parser.add_argument(
        "--salida", type=Path, default=BASE_DIR / "frontend" / "public" / "trazados.json"
    )
    parser.add_argument("--tolerancia", type=float, default=25, help="Simplificación, en metros")
    args = parser.parse_args()

    puntos: dict[str, Punto] = {}
    alta_velocidad: set[tuple[str, str]] = set()
    segundos: dict[tuple[str, str], int] = defaultdict(lambda: 10**9)
    for ruta in args.gtfs:
        loader = GtfsStaticLoader(ruta)
        puntos |= {p.parada_id: (p.latitud, p.longitud) for p in loader.cargar_paradas()}
        rapidas = {
            r.route_id
            for r in loader.cargar_rutas()
            if r.tipo_servicio.startswith(PREFIJO_ALTA_VELOCIDAD)
        }
        for viaje in loader.cargar_viajes():
            for a, b in pairwise(viaje.horarios):
                if a.parada_id != b.parada_id:
                    par = (min(a.parada_id, b.parada_id), max(a.parada_id, b.parada_id))
                    if viaje.route_id in rapidas:
                        alta_velocidad.add(par)
                    segundos[par] = min(segundos[par], max(b.llegada - a.salida, 60))
    logger.info("%d pares de paradas consecutivas", len(segundos))

    red = leer_vias(args.pbf)
    red.preparar(puntos.values())

    tramos: dict[str, str] = {}
    sin_trazado: list[str] = []
    for (a, b), tiempo in sorted(segundos.items()):
        kmh = distancia_m(puntos[a], puntos[b]) / tiempo * 3.6
        recorrido = red.recorrido(
            puntos[a],
            puntos[b],
            alta_velocidad=(a, b) in alta_velocidad or kmh >= KMH_ALTA_VELOCIDAD,
        )
        if recorrido is None:
            sin_trazado.append(clave_tramo(a, b))
            continue
        tramos[clave_tramo(a, b)] = codificar_polilinea(simplificar(recorrido, args.tolerancia))

    args.salida.write_text(
        json.dumps(
            {"fuente": "© colaboradores de OpenStreetMap (ODbL)", "tramos": tramos},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )
    logger.info(
        "%d tramos en %s (%d KB)", len(tramos), args.salida, args.salida.stat().st_size // 1024
    )
    if sin_trazado:
        logger.warning("%d sin trazado: %s", len(sin_trazado), ", ".join(sin_trazado))


if __name__ == "__main__":
    main()
