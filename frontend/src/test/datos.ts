import { Circulacion, Horario, Posicion } from "@/types/train";

/** Circulación de ejemplo; `campos` sobrescribe lo que haga falta en cada test. */
export function circulacion(campos: Partial<Circulacion> = {}): Circulacion {
  return {
    trip_id: "0019012026-12-21",
    codigo_tren: "00190",
    fecha: "2026-12-21",
    route_id: "R1",
    hora_salida: "10:00:00",
    hora_llegada: "12:00:00",
    delay_segundos: 0,
    cancelado: false,
    con_datos: true,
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
    codigo_tren: "00190",
    fecha: "2026-12-21",
    latitud: 40,
    longitud: -4,
    capturado_en: "2026-12-21T10:00:00Z",
    circulaciones: circulacion(),
    ...campos,
  };
}
