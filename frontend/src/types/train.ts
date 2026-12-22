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

export interface CirculacionComputed extends Circulacion {
  delay_minutos: number;
  tiempo_trayecto_minutos: number;
  delay_pct_trayecto: number;
  /** Si ya ha pasado su salida programada. */
  ha_salido: boolean;
}

export interface Filters {
  origen: string | null;
  destino: string | null;
  fechaDesde: Date | undefined;
  fechaHasta: Date | undefined;
  tipoServicio: string | null;
}
