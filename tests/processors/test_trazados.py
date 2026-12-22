"""Tests del cálculo de trazados sobre redes ferroviarias de juguete."""

import pytest

from src.processors.trazados import (
    Punto,
    RedFerroviaria,
    Via,
    clave_tramo,
    codificar_polilinea,
    distancia_m,
    simplificar,
)

#: A y B están a unos 17 km en línea recta. La vía convencional (1-2-3) da un pequeño rodeo por el
#: norte y la de alta velocidad (1-4-3), otro igual por el sur.
A: Punto = (40.0, -3.0)
B: Punto = (40.0, -2.8)
COORDENADAS: dict[int, Punto] = {1: A, 2: (40.02, -2.9), 3: B, 4: (39.98, -2.9)}
CONVENCIONAL = Via(nodos=(1, 2, 3))
RAPIDA = Via(nodos=(1, 4, 3), alta_velocidad=True)


def _red(*vias: Via, coordenadas: dict[int, Punto] = COORDENADAS) -> RedFerroviaria:
    red = RedFerroviaria(coordenadas, vias)
    red.preparar([A, B])
    return red


@pytest.mark.parametrize(("alta_velocidad", "intermedio"), [(False, 2), (True, 4)])
def test_recorrido_elige_la_linea_del_servicio(alta_velocidad: bool, intermedio: int):
    """Given: dos líneas paralelas. When: se busca el camino. Then: el de su tipo de servicio."""
    recorrido = _red(CONVENCIONAL, RAPIDA).recorrido(A, B, alta_velocidad=alta_velocidad)

    assert recorrido == [A, COORDENADAS[intermedio], B]


def test_recorrido_usa_la_otra_linea_si_es_la_unica():
    """Given: solo vía convencional. When: pasa un tren rápido. Then: va por ella."""
    recorrido = _red(CONVENCIONAL).recorrido(A, B, alta_velocidad=True)

    assert recorrido == [A, COORDENADAS[2], B]


def test_recorrido_encadena_vias_en_cualquier_sentido():
    """Given: dos vías dibujadas en sentidos opuestos. When: se recorren. Then: se unen."""
    red = _red(Via(nodos=(2, 1)), Via(nodos=(2, 3)))

    assert red.recorrido(A, B, alta_velocidad=False) == [A, COORDENADAS[2], B]
    assert red.recorrido(B, A, alta_velocidad=False) == [B, COORDENADAS[2], A]


def test_recorrido_evita_las_vias_de_servicio():
    """Given: un apartadero más corto. When: se busca el camino. Then: va por la vía general."""
    apartadero = Via(nodos=(1, 5, 3), servicio=True)
    red = _red(CONVENCIONAL, apartadero, coordenadas=COORDENADAS | {5: (40.0, -2.9)})

    assert red.recorrido(A, B, alta_velocidad=False) == [A, COORDENADAS[2], B]


def test_recorrido_sin_conexion_o_sin_vias_cerca():
    """Given: una vía cortada y una parada aislada. When: se busca. Then: None."""
    red = _red(Via(nodos=(1, 2)), Via(nodos=(3, 4)), coordenadas=COORDENADAS | {4: (40.0, -2.7)})

    assert red.recorrido(A, B, alta_velocidad=False) is None
    assert red.recorrido(A, (42.0, 2.0), alta_velocidad=False) is None


def test_recorrido_descarta_los_rodeos_absurdos():
    """Given: un camino mucho más largo que la recta. When: se limita el rodeo. Then: None."""
    red = _red(Via(nodos=(1, 2, 3)), coordenadas=COORDENADAS | {2: (40.3, -2.9)})

    assert red.recorrido(A, B, alta_velocidad=False, rodeo_maximo=5) is not None
    assert red.recorrido(A, B, alta_velocidad=False, rodeo_maximo=2) is None


def test_nodos_cercanos_acepta_todas_las_vias_de_la_estacion():
    """Given: dos vías a 50 y 150 m y otra a 900 m. When: se buscan. Then: solo las dos."""
    coordenadas: dict[int, Punto] = {1: (40.00045, -3.0), 2: (40.00135, -3.0), 3: (40.0081, -3.0)}
    coordenadas |= {n + 10: (lat, -3.1) for n, (lat, _) in coordenadas.items()}
    red = RedFerroviaria(coordenadas, [Via(nodos=(n, n + 10)) for n in (1, 2, 3)])

    assert set(red.nodos_cercanos(A)) == {1, 2}


def test_simplificar_quita_solo_los_puntos_alineados():
    """Given: un punto casi alineado con sus vecinos y otro lejos. When: se simplifica. Then: cae el primero."""
    puntos: list[Punto] = [(40.0, -3.0), (40.02501, -2.95), (40.05, -2.9), (40.0, -2.8)]

    assert simplificar(puntos, 25) == [puntos[0], puntos[2], puntos[3]]
    assert simplificar(puntos[:2], 25) == puntos[:2]


def test_codificar_polilinea_ejemplo_de_la_documentacion():
    """Given: el ejemplo oficial del formato. When: se codifica. Then: el texto publicado."""
    puntos = [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]

    assert codificar_polilinea(puntos) == "_p~iF~ps|U_ulLnnqC_mqNvxq`@"


def test_clave_tramo_es_igual_en_los_dos_sentidos():
    """Given: un par de paradas. When: se piden en los dos órdenes. Then: la misma clave."""
    assert clave_tramo("17000", "04040") == clave_tramo("04040", "17000") == "04040-17000"


def test_distancia_m():
    """Given: un grado de latitud. When: se mide. Then: unos 111 km."""
    assert distancia_m((40.0, -3.0), (41.0, -3.0)) == pytest.approx(111_195, rel=1e-3)
