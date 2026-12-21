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
  updated_at: string | null;
  rutas: Ruta | null;
}

export interface CirculacionComputed extends Circulacion {
  delay_minutos: number;
  tiempo_trayecto_minutos: number;
  delay_pct_trayecto: number;
  /** Si ya ha pasado su salida programada; solo estos cuentan en las métricas. */
  ha_salido: boolean;
}

export interface Filters {
  origen: string | null;
  destino: string | null;
  fechaDesde: Date | undefined;
  fechaHasta: Date | undefined;
  tipoServicio: string | null;
}
