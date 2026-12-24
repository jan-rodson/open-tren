import { Severidad } from "@/lib/trenes";

/**
 * Aspecto de cada nivel de retraso. El tamaño también crece con él, para no depender solo del color.
 */
export const NIVELES: { nivel: Severidad | null; nombre: string; color: string; radio: number }[] = [
  { nivel: "ok", nombre: "Hasta 2 min", color: "hsl(var(--delay-ok))", radio: 4 },
  { nivel: "warn", nombre: "3–10 min", color: "hsl(var(--delay-warn))", radio: 5 },
  { nivel: "severe", nombre: "Más de 10 min", color: "hsl(var(--delay-severe))", radio: 6.5 },
  { nivel: null, nombre: "Sin datos", color: "hsl(var(--muted-foreground))", radio: 4 },
];

export function aspecto(nivel: Severidad | null) {
  return NIVELES.find((n) => n.nivel === nivel)!;
}
