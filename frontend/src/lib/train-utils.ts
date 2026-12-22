import { Circulacion, CirculacionComputed, ClaveTren } from "@/types/train";
import { instanteMadrid } from "@/lib/fechas";

const MINUTOS_DIA = 24 * 60;

export function timeToMinutes(time: string | null): number {
  if (!time) return 0;
  const parts = time.split(":");
  return parseInt(parts[0]) * 60 + parseInt(parts[1]);
}

/** Si la salida programada del tren ya ha pasado. */
export function haSalido(c: Pick<Circulacion, "fecha" | "hora_salida">, ahora: Date): boolean {
  if (!c.fecha || !c.hora_salida) return false;
  return `${c.fecha}T${c.hora_salida}` <= instanteMadrid(ahora);
}

export function computeFields(c: Circulacion, ahora: Date): CirculacionComputed {
  const delayMin = (c.delay_segundos ?? 0) / 60;
  const salidaMin = timeToMinutes(c.hora_salida);
  const llegadaMin = timeToMinutes(c.hora_llegada);
  let trayecto = llegadaMin - salidaMin;
  if (trayecto < 0) trayecto += MINUTOS_DIA; // llega pasada la medianoche
  const pct = trayecto > 0 ? (delayMin / trayecto) * 100 : 0;

  return {
    ...c,
    delay_minutos: Math.round(delayMin * 10) / 10,
    tiempo_trayecto_minutos: trayecto,
    delay_pct_trayecto: Math.round(pct * 10) / 10,
    ha_salido: haSalido(c, ahora),
  };
}

/**
 * Separa lo que cuenta en las métricas de puntualidad de lo que no.
 *
 * - `salidos`: trenes cuya salida programada ya ha pasado. Uno que aún no ha salido no es puntual.
 * - `cancelados`: no son puntuales ni llegan tarde; se cuentan aparte, hayan debido salir o no.
 */
export function clasificar(circulaciones: CirculacionComputed[]): {
  salidos: CirculacionComputed[];
  cancelados: CirculacionComputed[];
} {
  return {
    salidos: circulaciones.filter((c) => c.ha_salido && !c.cancelado),
    cancelados: circulaciones.filter((c) => c.cancelado),
  };
}

export function getDelaySeverity(delayMin: number): "ok" | "warn" | "severe" {
  if (delayMin <= 2) return "ok";
  if (delayMin <= 10) return "warn";
  return "severe";
}

/** Página principal con ese tren elegido en el mapa. */
export function enlaceMapa({ codigo_tren, fecha }: ClaveTren): string {
  return `/?${new URLSearchParams({ tren: codigo_tren, fecha })}`;
}
