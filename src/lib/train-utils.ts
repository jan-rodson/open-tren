import { Circulacion, CirculacionComputed } from "@/types/train";

export function timeToMinutes(time: string | null): number {
  if (!time) return 0;
  const parts = time.split(":");
  return parseInt(parts[0]) * 60 + parseInt(parts[1]);
}

export function computeFields(c: Circulacion): CirculacionComputed {
  const delayMin = (c.delay_segundos ?? 0) / 60;
  const salidaMin = timeToMinutes(c.hora_salida);
  const llegadaMin = timeToMinutes(c.hora_llegada);
  let trayecto = llegadaMin - salidaMin;
  if (trayecto <= 0) trayecto = 1; // avoid division by zero
  const pct = (delayMin / trayecto) * 100;

  return {
    ...c,
    delay_minutos: Math.round(delayMin * 10) / 10,
    tiempo_trayecto_minutos: trayecto,
    delay_pct_trayecto: Math.round(pct * 10) / 10,
  };
}

export function getDelaySeverity(delayMin: number): "ok" | "warn" | "severe" {
  if (delayMin <= 2) return "ok";
  if (delayMin <= 10) return "warn";
  return "severe";
}
