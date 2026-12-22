import { Circulacion, Filters, Horario, Posicion, Viaje } from "@/types/train";

export const SIN_FILTROS: Filters = {
  numero: null,
  origen: null,
  destino: null,
  fechaDesde: undefined,
  fechaHasta: undefined,
  tipoServicio: null,
};

/** Resultado de búsqueda de ejemplo: el tren de `circulacion()`, de 10:00 a 12:00 en Madrid. */
export function viaje(campos: Partial<Viaje> = {}): Viaje {
  return {
    codigo_tren: "001901",
    fecha: "2026-12-21",
    numero: "001901",
    route_id: "R1",
    subida: "00004",
    bajada: "00001",
    salida: "2026-12-21T09:00:00+00:00",
    llegada: "2026-12-21T11:00:00+00:00",
    delay_segundos: 0,
    cancelado: false,
    ...campos,
  };
}

/** Circulación de ejemplo; `campos` sobrescribe lo que haga falta en cada test. */
export function circulacion(campos: Partial<Circulacion> = {}): Circulacion {
  return {
    trip_id: "0019012026-12-01",
    codigo_tren: "001901",
    fecha: "2026-12-21",
    route_id: "R1",
    hora_salida: "10:00:00",
    hora_llegada: "12:00:00",
    delay_segundos: 0,
    cancelado: false,
    con_datos: true,
    principal: null,
    proxima_parada: null,
    updated_at: null,
    rutas: { route_id: "R1", tipo_servicio: "AVE", origen_nombre: "Madrid", destino_nombre: "Sevilla" },
    ...campos,
  };
}

/** Horario de ejemplo por Madrid, Toledo, Córdoba y Sevilla, una parada cada media hora. */
export function horarios(): Horario[] {
  return ["Madrid", "Toledo", "Córdoba", "Sevilla"].map((nombre, i) => {
    const hora = new Date(Date.UTC(2026, 11, 21, 9, 30 * i)).toISOString();
    const parada_id = `0000${4 - i}`;
    return {
      orden: i + 1,
      parada_id,
      llegada: hora,
      salida: hora,
      paradas: { parada_id, nombre, latitud: 40 - i, longitud: -4 },
    };
  });
}

/** Posición de ejemplo, con el tren de `circulacion()`. */
export function posicion(campos: Partial<Posicion> = {}): Posicion {
  return {
    vehiculo_id: "V1",
    codigo_tren: "001901",
    fecha: "2026-12-21",
    latitud: 40,
    longitud: -4,
    capturado_en: "2026-12-21T10:00:00Z",
    circulaciones: circulacion(),
    ...campos,
  };
}
