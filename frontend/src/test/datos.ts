import { Circulacion } from "@/types/train";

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
    updated_at: null,
    rutas: { route_id: "R1", tipo_servicio: "AVE", origen_nombre: "Madrid", destino_nombre: "Sevilla" },
    ...campos,
  };
}
