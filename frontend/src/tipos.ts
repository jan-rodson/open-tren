/** Relación entre dos ciudades con un tipo de tren. */
export interface Ruta {
  route_id: string;
  tipo_servicio: string;
  origen_nombre: string;
  destino_nombre: string;
}

export interface Parada {
  parada_id: string;
  nombre: string;
  latitud: number;
  longitud: number;
}

/** Estación elegida en un filtro. */
export type Estacion = Pick<Parada, "parada_id" | "nombre">;

/** Lo que identifica a un tren de un día concreto. */
export interface ClaveTren {
  codigo_tren: string;
  fecha: string;
}

export interface Circulacion {
  codigo_tren: string;
  delay_segundos: number;
  /** Si Renfe ha informado alguna vez del tren; si no, su retraso no se sabe aunque ponga 0. */
  con_datos: boolean;
  cancelado: boolean;
  /** Código del tren al que pertenece este número, o `null` si es el principal. */
  principal: string | null;
  ruta: Ruta | null;
}

/** Paso programado de un tren por una parada. */
export interface Horario {
  orden: number;
  llegada: string;
  salida: string;
  parada: Parada;
}

/** Retraso anunciado para la próxima parada en un momento dado. */
export interface Observacion {
  capturado_en: string;
  parada_id: string | null;
  delay_segundos: number;
}

/** Última posición conocida de un vehículo. */
export interface Posicion {
  vehiculo_id: string;
  codigo_tren: string;
  fecha: string | null;
  latitud: number;
  longitud: number;
  capturado_en: string;
  /** `null` si el tren no está en los horarios publicados (servicios especiales). */
  circulacion: Circulacion | null;
}

/** Retraso medio entre dos paradas consecutivas, en cualquiera de los dos sentidos. */
export interface RetrasoTramo {
  parada_a: string;
  parada_b: string;
  trenes: number;
  delay_segundos: number;
}

/** Tren de un día que cumple una búsqueda, en el trayecto buscado o, si no se dice, en el suyo. */
export interface Viaje extends ClaveTren {
  /** Código por el que se ha encontrado: un tren se vende con varios. */
  numero: string;
  route_id: string;
  /** Paradas donde empieza y acaba el trayecto. */
  subida: string;
  bajada: string;
  salida: string;
  llegada: string;
  /** Retraso al llegar a `bajada`; el último conocido si aún no ha llegado, `null` si no se sabe. */
  delay_segundos: number | null;
  cancelado: boolean;
}

/** Un viaje con su ruta y en qué punto está ahora. */
export interface Tren extends Viaje {
  ruta: Ruta | null;
  /** Si ya ha pasado la salida programada de `subida`. */
  ha_salido: boolean;
  /** Si, con su retraso, ya ha debido llegar a `bajada`. */
  ha_llegado: boolean;
}

/** Tren del que se conoce el retraso. */
export type TrenMedido = Tren & { delay_segundos: number };

export interface Filtros {
  /** Número comercial del tren, el del billete. */
  numero: string | null;
  /** Dos paradas cualesquiera del recorrido, no solo la primera y la última. */
  origen: Estacion | null;
  destino: Estacion | null;
  fechaDesde: Date | undefined;
  fechaHasta: Date | undefined;
  tipoServicio: string | null;
}
