import { Severidad } from "@/lib/mapa";

/**
 * Aspecto de cada nivel de retraso. El tamaño también crece con él, para no depender solo del color.
 */
export const SEVERIDADES: { nivel: Severidad | null; nombre: string; color: string; radio: number }[] = [
  { nivel: "ok", nombre: "Hasta 2 min", color: "hsl(var(--delay-ok))", radio: 5 },
  { nivel: "warn", nombre: "3–10 min", color: "hsl(var(--delay-warn))", radio: 6.5 },
  { nivel: "severe", nombre: "Más de 10 min", color: "hsl(var(--delay-severe))", radio: 8 },
  { nivel: null, nombre: "Sin datos", color: "hsl(var(--muted-foreground))", radio: 5 },
];

export function aspecto(nivel: Severidad | null) {
  return SEVERIDADES.find((s) => s.nivel === nivel)!;
}
