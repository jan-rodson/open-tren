export interface Ruta {
  route_id: string;
  tipo_servicio: string | null;
  origen_nombre: string | null;
  destino_nombre: string | null;
}

export interface Circulacion {
  trip_id: string;
  codigo_tren: string | null;
  fecha: string | null;
  route_id: string | null;
  hora_salida: string | null;
  hora_llegada: string | null;
  delay_segundos: number | null;
  cancelado: boolean;
  /** Si Renfe ha informado alguna vez de su retraso; si no, no se sabe si fue puntual. */
  con_datos: boolean;
  /** Código del tren al que pertenece este número, o `null` si es el principal. */
  principal: string | null;
  /** Parada a la que iba en la última captura. */
  proxima_parada: string | null;
  updated_at: string | null;
  rutas: Ruta | null;
}

export interface Parada {
  parada_id: string;
  nombre: string;
  latitud: number;
  longitud: number;
}

/** Paso programado de un tren por una parada. */
export interface Horario {
  orden: number;
  parada_id: string;
  llegada: string;
  salida: string;
  paradas: Parada;
}

/** Retraso anunciado para la próxima parada en un momento dado. */
export interface Observacion {
  capturado_en: string;
  parada_id: string | null;
  delay_segundos: number;
}

/** Retraso medio entre dos paradas consecutivas, en cualquiera de los dos sentidos. */
export interface RetrasoTramo {
  parada_a: string;
  parada_b: string;
  trenes: number;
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
  circulaciones: Circulacion | null;
}

/** Lo que identifica a un tren de un día concreto. */
export interface ClaveTren {
  codigo_tren: string;
  fecha: string;
}

/** Tren de un día que cumple una búsqueda, en el trayecto buscado o, si no se dice, en el suyo. */
export interface Viaje extends ClaveTren {
  /** Código por el que se ha encontrado: un tren se vende con varios. */
  numero: string;
  route_id: string | null;
  /** Paradas donde empieza y acaba el trayecto. */
  subida: string;
  bajada: string;
  salida: string;
  llegada: string;
  /** Retraso al llegar a `bajada`; el último conocido si aún no ha llegado, `null` si no se sabe. */
  delay_segundos: number | null;
  cancelado: boolean;
}

export interface CirculacionComputed extends Viaje {
  rutas: Ruta | null;
  delay_minutos: number;
  delay_pct_trayecto: number;
  /** Si ya ha pasado la salida programada de `subida`. */
  ha_salido: boolean;
  /** Si, con su retraso, ya ha debido llegar a `bajada`. */
  ha_llegado: boolean;
}

export interface Filters {
  /** Número comercial del tren, el del billete. */
  numero: string | null;
  /** Dos paradas cualesquiera del recorrido, no solo la primera y la última. */
  origen: Parada | null;
  destino: Parada | null;
  fechaDesde: Date | undefined;
  fechaHasta: Date | undefined;
  tipoServicio: string | null;
}
