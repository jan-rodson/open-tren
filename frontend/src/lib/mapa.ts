import { getDelaySeverity } from "@/lib/train-utils";
import { Horario, Observacion, Parada, Posicion } from "@/types/train";

/** Latitud y longitud en grados. */
export type Punto = [number, number];

export type Severidad = ReturnType<typeof getDelaySeverity>;

/**
 * Trazado de la vía entre pares de paradas consecutivas (`/trazados.json`).
 *
 * La clave es `<parada menor>-<parada mayor>` y la polilínea va siempre en ese sentido.
 */
export type Trazados = Record<string, string>;

/** Una posición más antigua ya no dice dónde está el tren: la ingesta se ha parado. */
const ANTIGUEDAD_MAXIMA_MS = 10 * 60 * 1000;

export interface ParadaSeguida {
  orden: number;
  parada: Parada;
  llegada: string;
  salida: string;
  /** `proxima`: el retraso es el previsto al llegar, todavía puede cambiar. */
  estado: "pasada" | "proxima" | "pendiente";
  /** Minutos de retraso, o `null` si no se sabe. */
  retraso: number | null;
}

/** Tramo del recorrido, con el retraso con el que se hizo. */
export interface Tramo {
  puntos: Punto[];
  recorrido: boolean;
  retraso: number | null;
}

/** Retraso en minutos enteros, como se muestra en el mapa. */
export function minutosRetraso(segundos: number | null): number {
  return Math.round((segundos ?? 0) / 60);
}

/** Decodifica una «encoded polyline» de 5 decimales. */
export function decodificarPolilinea(texto: string): Punto[] {
  const puntos: Punto[] = [];
  let indice = 0;
  let latitud = 0;
  let longitud = 0;

  const siguiente = () => {
    let valor = 0;
    let desplazamiento = 0;
    let trozo: number;
    do {
      trozo = texto.charCodeAt(indice++) - 63;
      valor |= (trozo & 0x1f) << desplazamiento;
      desplazamiento += 5;
    } while (trozo >= 0x20);
    return valor & 1 ? ~(valor >> 1) : valor >> 1;
  };

  while (indice < texto.length) {
    latitud += siguiente();
    longitud += siguiente();
    puntos.push([latitud / 1e5, longitud / 1e5]);
  }
  return puntos;
}

/** Vía entre dos paradas consecutivas, o la línea recta si no se conoce su trazado. */
export function viaEntre(trazados: Trazados, origen: Parada, destino: Parada): Punto[] {
  const directo = origen.parada_id < destino.parada_id;
  const [menor, mayor] = directo ? [origen, destino] : [destino, origen];
  const trazado = trazados[`${menor.parada_id}-${mayor.parada_id}`];
  if (!trazado) {
    return [
      [origen.latitud, origen.longitud],
      [destino.latitud, destino.longitud],
    ];
  }
  const puntos = decodificarPolilinea(trazado);
  return directo ? puntos : puntos.reverse();
}

/**
 * Paradas de un tren con el retraso con el que pasó por cada una.
 *
 * El feed solo informa de la próxima parada, así que la última observación de cada una es el
 * retraso con el que se llegó. Las que se pasaron sin que diera tiempo a observarlas quedan sin él.
 */
export function seguirParadas(
  horarios: Horario[],
  observaciones: Observacion[],
  ahora: Date,
): ParadaSeguida[] {
  const retrasos = new Map<string, number>();
  let proxima = -1;
  let ultimoRetraso = 0;
  for (const { parada_id, delay_segundos } of observaciones) {
    ultimoRetraso = delay_segundos;
    if (parada_id === null) continue;
    retrasos.set(parada_id, delay_segundos);
    proxima = Math.max(proxima, horarios.findIndex((h) => h.parada_id === parada_id));
  }

  const yaPaso = (instante: string, retraso: number) =>
    Date.parse(instante) + retraso * 1000 < ahora.getTime();
  const final = horarios[horarios.length - 1];
  if (final !== undefined && yaPaso(final.llegada, ultimoRetraso)) {
    proxima = horarios.length;
  } else if (proxima === -1) {
    // Sin observaciones solo queda el horario.
    proxima = horarios.findIndex((h) => !yaPaso(h.salida, ultimoRetraso));
  }

  return horarios.map(({ orden, llegada, salida, paradas }, i) => {
    const retraso = i <= proxima ? retrasos.get(paradas.parada_id) : undefined;
    return {
      orden,
      parada: paradas,
      llegada,
      salida,
      estado: i < proxima ? "pasada" : i === proxima ? "proxima" : "pendiente",
      retraso: retraso === undefined ? null : minutosRetraso(retraso),
    };
  });
}

/** Recorrido de un tren, partido en los tramos entre sus paradas. */
export function tramosRecorrido(paradas: ParadaSeguida[], trazados: Trazados): Tramo[] {
  return paradas.slice(1).map((destino, i) => ({
    puntos: viaEntre(trazados, paradas[i].parada, destino.parada),
    recorrido: destino.estado === "pasada",
    retraso: destino.estado === "pasada" ? destino.retraso : null,
  }));
}

/** Severidad del retraso de un vehículo, o `null` si su tren no está en los horarios. */
export function severidadPosicion({ circulaciones }: Posicion): Severidad | null {
  return circulaciones ? getDelaySeverity(minutosRetraso(circulaciones.delay_segundos)) : null;
}

/** Descarta las posiciones que ya no dicen dónde está el tren. */
export function posicionesRecientes(posiciones: Posicion[], ahora: Date): Posicion[] {
  return posiciones.filter(
    (p) => ahora.getTime() - Date.parse(p.capturado_en) < ANTIGUEDAD_MAXIMA_MS,
  );
}
