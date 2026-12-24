import { Severidad, severidad } from "@/lib/trenes";
import { Horario, Observacion, Parada, Posicion, RetrasoTramo } from "@/tipos";

/** Latitud y longitud en grados. */
export type Punto = [number, number];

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
  /** Si el retraso se deduce del de las paradas de alrededor. */
  estimado: boolean;
}

/** Tramo del recorrido, con el retraso al llegar o, si aún no se ha hecho, con el previsto. */
export interface Tramo {
  puntos: Punto[];
  recorrido: boolean;
  retraso: number | null;
}

/** Tramo de la red con el retraso medio de los trenes que lo recorrieron. */
export interface TramoRed {
  clave: string;
  extremos: [Parada, Parada];
  puntos: Punto[];
  retraso: number;
  trenes: number;
}

/** Retraso en minutos enteros, como se muestra en el mapa. */
export function enMinutos(segundos: number): number {
  return Math.round(segundos / 60);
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
 * retraso con el que se llegó. Las que se pasaron sin observar se estiman si están entre dos
 * observadas; si no, quedan sin retraso.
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
    proxima = Math.max(proxima, horarios.findIndex((h) => h.parada.parada_id === parada_id));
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

  const observados = horarios.map(({ parada }, i) => {
    const retraso = i <= proxima ? retrasos.get(parada.parada_id) : undefined;
    return retraso === undefined ? null : enMinutos(retraso);
  });
  return horarios.map(({ orden, llegada, salida, parada }, i) => {
    const estimacion = observados[i] === null ? interpolar(observados, i) : null;
    return {
      orden,
      parada,
      llegada,
      salida,
      estado: i < proxima ? "pasada" : i === proxima ? "proxima" : "pendiente",
      retraso: observados[i] ?? estimacion,
      estimado: estimacion !== null,
    };
  });
}

/** Valor intermedio entre los conocidos a ambos lados de `i`, o `null` si falta alguno. */
function interpolar(valores: (number | null)[], i: number): number | null {
  let antes = i;
  while (antes >= 0 && valores[antes] === null) antes--;
  let despues = i;
  while (despues < valores.length && valores[despues] === null) despues++;
  if (antes < 0 || despues === valores.length) return null;

  const inicial = valores[antes]!;
  return Math.round(inicial + ((valores[despues]! - inicial) * (i - antes)) / (despues - antes));
}

/** Recorrido de un tren, partido en los tramos entre sus paradas. */
export function tramosRecorrido(paradas: ParadaSeguida[], trazados: Trazados): Tramo[] {
  const previsto = paradas.find((p) => p.estado === "proxima")?.retraso ?? null;
  return paradas.slice(1).map((destino, i) => {
    const recorrido = destino.estado === "pasada";
    return {
      puntos: viaEntre(trazados, paradas[i].parada, destino.parada),
      recorrido,
      retraso: recorrido ? destino.retraso : previsto,
    };
  });
}

/**
 * Tramos de la red listos para pintar, de más largo a más corto.
 *
 * Un tren directo y uno con paradas comparten vía: el tramo corto, más concreto, queda encima.
 */
export function tramosRed(retrasos: RetrasoTramo[], paradas: Parada[], trazados: Trazados): TramoRed[] {
  const porId = new Map(paradas.map((p) => [p.parada_id, p]));
  const distancia = ({ extremos: [a, b] }: TramoRed) =>
    Math.hypot(a.latitud - b.latitud, a.longitud - b.longitud);
  return retrasos
    .flatMap(({ parada_a, parada_b, trenes, delay_segundos }) => {
      const a = porId.get(parada_a);
      const b = porId.get(parada_b);
      if (!a || !b) return [];
      return [
        {
          clave: `${parada_a}-${parada_b}`,
          extremos: [a, b] as [Parada, Parada],
          puntos: viaEntre(trazados, a, b),
          retraso: enMinutos(delay_segundos),
          trenes,
        },
      ];
    })
    .sort((x, y) => distancia(y) - distancia(x));
}

/** Minutos de retraso de un vehículo, o `null` si Renfe no informa de su tren. */
export function retrasoPosicion({ circulacion }: Posicion): number | null {
  return circulacion?.con_datos ? enMinutos(circulacion.delay_segundos) : null;
}

/** Severidad del retraso de un vehículo, o `null` si no se sabe. */
export function severidadPosicion(posicion: Posicion): Severidad | null {
  const minutos = retrasoPosicion(posicion);
  return minutos === null ? null : severidad(minutos);
}

/** Descarta las posiciones que ya no dicen dónde está el tren. */
export function posicionesRecientes(posiciones: Posicion[], ahora: Date): Posicion[] {
  return posiciones.filter(
    (p) => ahora.getTime() - Date.parse(p.capturado_en) < ANTIGUEDAD_MAXIMA_MS,
  );
}
