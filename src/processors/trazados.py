"""Trazado de las vías entre paradas consecutivas.

El GTFS de Renfe no trae `shapes.txt`. El recorrido entre dos paradas seguidas se calcula como el
camino más corto por la red ferroviaria de OpenStreetMap. Se guarda por par de paradas y no por
viaje porque los `trip_id` cambian con cada GTFS y los pares casi nunca.
"""

import heapq
import math
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

#: Latitud y longitud, en grados.
Punto = tuple[float, float]

RADIO_TIERRA_M = 6_371_000
#: Lado de las celdas del índice espacial, en grados (algo más de 1 km).
CELDA = 0.01


@dataclass(frozen=True)
class Via:
    """Tramo de vía de OpenStreetMap."""

    nodos: tuple[int, ...]
    alta_velocidad: bool = False
    #: Vía de servicio: apartaderos, escapes, playas de vías.
    servicio: bool = False


def distancia_m(a: Punto, b: Punto) -> float:
    """Distancia en metros entre dos puntos cercanos (proyección equirrectangular)."""
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(x, math.radians(b[0] - a[0])) * RADIO_TIERRA_M


@dataclass
class _Arista:
    destino: int
    nodos: tuple[int, ...]
    metros: float
    via: Via


@dataclass
class RedFerroviaria:
    """Grafo de vías donde buscar el recorrido entre dos paradas."""

    coordenadas: Mapping[int, Punto]
    vias: Sequence[Via]
    #: Distancia máxima entre una parada y su vía más cercana.
    radio_m: float = 1000
    #: Se aceptan todas las vías hasta esta distancia extra: una estación tiene muchas.
    margen_m: float = 200
    _celdas: dict[tuple[int, int], list[tuple[int, int]]] = field(init=False)
    _grafo: dict[int, list[_Arista]] = field(init=False)

    def __post_init__(self) -> None:
        """Indexa los nodos por celda para encontrar las vías de cada parada."""
        self._celdas = defaultdict(list)
        for indice, via in enumerate(self.vias):
            for nodo in via.nodos:
                self._celdas[self._celda(self.coordenadas[nodo])].append((nodo, indice))
        self._grafo = {}

    @staticmethod
    def _celda(punto: Punto) -> tuple[int, int]:
        return math.floor(punto[0] / CELDA), math.floor(punto[1] / CELDA)

    def nodos_cercanos(self, punto: Punto) -> dict[int, float]:
        """Nodo más próximo de cada vía junto a una parada, con su distancia en metros.

        Args:
            punto: Coordenadas de la parada.

        Returns:
            Diccionario `nodo -> metros`; vacío si no hay ninguna vía en `radio_m`.
        """
        fila, columna = self._celda(punto)
        por_via: dict[int, tuple[float, int]] = {}
        for i in range(fila - 1, fila + 2):
            for j in range(columna - 2, columna + 3):
                for nodo, via in self._celdas.get((i, j), ()):
                    candidato = (distancia_m(punto, self.coordenadas[nodo]), nodo)
                    if candidato[0] <= self.radio_m and candidato < por_via.get(via, (math.inf, 0)):
                        por_via[via] = candidato
        if not por_via:
            return {}
        limite = min(por_via.values())[0] + self.margen_m
        return {nodo: metros for metros, nodo in por_via.values() if metros <= limite}

    def preparar(self, paradas: Iterable[Punto]) -> None:
        """Construye el grafo, con nodos solo en los empalmes y junto a las paradas.

        Args:
            paradas: Coordenadas de todas las paradas entre las que se buscará recorrido.
        """
        usos: dict[int, int] = defaultdict(int)
        for via in self.vias:
            for nodo in via.nodos:
                usos[nodo] += 1
            usos[via.nodos[0]] += 1
            usos[via.nodos[-1]] += 1
        claves = {nodo for nodo, veces in usos.items() if veces > 1}
        for parada in paradas:
            claves.update(self.nodos_cercanos(parada))

        self._grafo = defaultdict(list)
        for via in self.vias:
            inicio, metros = 0, 0.0
            for i in range(1, len(via.nodos)):
                metros += distancia_m(
                    self.coordenadas[via.nodos[i - 1]], self.coordenadas[via.nodos[i]]
                )
                if via.nodos[i] in claves:
                    nodos = via.nodos[inicio : i + 1]
                    self._grafo[nodos[0]].append(_Arista(nodos[-1], nodos, metros, via))
                    self._grafo[nodos[-1]].append(_Arista(nodos[0], nodos[::-1], metros, via))
                    inicio, metros = i, 0.0

    def recorrido(
        self, origen: Punto, destino: Punto, *, alta_velocidad: bool, rodeo_maximo: float = 4
    ) -> list[Punto] | None:
        """Camino por las vías entre dos paradas consecutivas.

        Args:
            origen: Coordenadas de la primera parada.
            destino: Coordenadas de la segunda.
            alta_velocidad: Si los trenes van por la línea de alta velocidad cuando hay una
                paralela a la convencional.
            rodeo_maximo: Se descarta un camino que mida más de tantas veces la línea recta.

        Returns:
            Puntos del recorrido, o `None` si no hay un camino razonable.
        """
        salidas, llegadas = self.nodos_cercanos(origen), self.nodos_cercanos(destino)
        if not salidas or not llegadas:
            return None

        def coste(arista: _Arista) -> float:
            factor = 1.0
            if arista.via.alta_velocidad != alta_velocidad:
                factor *= 1.5 if alta_velocidad else 2.0
            if arista.via.servicio:
                factor *= 3.0
            return arista.metros * factor

        costes = dict(salidas)
        previos: dict[int, tuple[int, _Arista]] = {}
        cerrados: set[int] = set()
        cola = [(metros, nodo) for nodo, metros in salidas.items()]
        heapq.heapify(cola)
        tope = max(distancia_m(origen, destino), 1000) * rodeo_maximo * 2
        mejor: tuple[float, int] | None = None

        while cola:
            acumulado, nodo = heapq.heappop(cola)
            if nodo in cerrados:
                continue
            if acumulado > tope or (mejor is not None and acumulado >= mejor[0]):
                break
            cerrados.add(nodo)
            if nodo in llegadas:
                candidato = (acumulado + llegadas[nodo], nodo)
                mejor = candidato if mejor is None else min(mejor, candidato)
            for arista in self._grafo.get(nodo, ()):
                nuevo = acumulado + coste(arista)
                if nuevo < costes.get(arista.destino, math.inf):
                    costes[arista.destino] = nuevo
                    previos[arista.destino] = (nodo, arista)
                    heapq.heappush(cola, (nuevo, arista.destino))

        if mejor is None:
            return None

        aristas: list[_Arista] = []
        nodo = mejor[1]
        while nodo in previos:
            nodo, arista = previos[nodo]
            aristas.append(arista)
        aristas.reverse()

        if sum(a.metros for a in aristas) > max(distancia_m(origen, destino), 1000) * rodeo_maximo:
            return None
        puntos = [self.coordenadas[nodo]]
        for arista in aristas:
            puntos += [self.coordenadas[n] for n in arista.nodos[1:]]
        return puntos


def simplificar(puntos: Sequence[Punto], tolerancia_m: float) -> list[Punto]:
    """Quita los puntos que se separan menos de `tolerancia_m` del trazado (Douglas-Peucker)."""
    if len(puntos) < 3:
        return list(puntos)

    conservados = {0, len(puntos) - 1}
    pendientes = [(0, len(puntos) - 1)]
    while pendientes:
        inicio, fin = pendientes.pop()
        peor, indice = 0.0, 0
        for i in range(inicio + 1, fin):
            separacion = _distancia_a_segmento_m(puntos[i], puntos[inicio], puntos[fin])
            if separacion > peor:
                peor, indice = separacion, i
        if peor > tolerancia_m:
            conservados.add(indice)
            pendientes += [(inicio, indice), (indice, fin)]
    return [puntos[i] for i in sorted(conservados)]


def _distancia_a_segmento_m(p: Punto, a: Punto, b: Punto) -> float:
    """Distancia en metros de `p` al segmento `a`-`b`."""
    escala = math.cos(math.radians(a[0]))
    px, py = (p[1] - a[1]) * escala, p[0] - a[0]
    bx, by = (b[1] - a[1]) * escala, b[0] - a[0]
    largo = bx * bx + by * by
    t = 0.0 if largo == 0 else max(0.0, min(1.0, (px * bx + py * by) / largo))
    return math.radians(math.hypot(px - t * bx, py - t * by)) * RADIO_TIERRA_M


def codificar_polilinea(puntos: Iterable[Punto]) -> str:
    """Codifica un trazado en el formato «encoded polyline» de Google, con 5 decimales."""
    salida: list[str] = []
    anterior = (0, 0)
    for latitud, longitud in puntos:
        actual = (round(latitud * 1e5), round(longitud * 1e5))
        for valor, previo in zip(actual, anterior, strict=True):
            diferencia = valor - previo
            resto = ~(diferencia << 1) if diferencia < 0 else diferencia << 1
            while resto >= 0x20:
                salida.append(chr((0x20 | (resto & 0x1F)) + 63))
                resto >>= 5
            salida.append(chr(resto + 63))
        anterior = actual
    return "".join(salida)


def clave_tramo(a: str, b: str) -> str:
    """Clave de un par de paradas, igual en los dos sentidos: el trazado va del menor al mayor."""
    return f"{min(a, b)}-{max(a, b)}"
