import { FRANJAS } from "@/lib/trenes";

/** Aspecto de cada franja de retraso. El tamaño también crece con ella, para no depender solo del color. */
export const ASPECTOS: { franja: number | null; nombre: string; color: string; radio: number }[] = [
  ...FRANJAS.map(({ nombre }, i) => ({ franja: i, nombre, color: `hsl(var(--delay-${i}))`, radio: 4 + i * 0.6 })),
  { franja: null, nombre: "Sin datos", color: "hsl(var(--muted-foreground))", radio: 4 },
];

export function aspecto(franja: number | null) {
  return ASPECTOS.find((a) => a.franja === franja)!;
}
