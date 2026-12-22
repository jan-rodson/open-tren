import { format } from "date-fns";
import { Filters } from "@/types/train";

/**
 * Fecha de calendario `YYYY-MM-DD` tal y como la eligió el usuario.
 *
 * No usar `toISOString()`: convierte a UTC y en España la medianoche local cae en el día anterior.
 */
export function fechaLocalISO(fecha: Date): string {
  return format(fecha, "yyyy-MM-dd");
}

/** Instante en hora de Madrid, `YYYY-MM-DDTHH:MM:SS`: la zona de los horarios de Renfe. */
export function instanteMadrid(instante: Date): string {
  // El formato sueco es `YYYY-MM-DD HH:MM:SS`.
  return instante.toLocaleString("sv-SE", { timeZone: "Europe/Madrid" }).replace(" ", "T");
}

/**
 * Rango de fechas que se consulta, ambos extremos incluidos.
 *
 * La base contiene también los viajes programados de los próximos días: si no se elige fecha
 * final, el rango acaba hoy (o en la fecha inicial, si es futura).
 */
export function rangoConsulta(
  { fechaDesde, fechaHasta }: Pick<Filters, "fechaDesde" | "fechaHasta">,
  ahora: Date = new Date(),
): { desde: string | null; hasta: string } {
  const desde = fechaDesde ? fechaLocalISO(fechaDesde) : null;
  if (fechaHasta) return { desde, hasta: fechaLocalISO(fechaHasta) };

  const hoy = instanteMadrid(ahora).slice(0, 10);
  return { desde, hasta: desde !== null && desde > hoy ? desde : hoy };
}

/** Hora de Madrid, `HH:MM`, de un instante ISO. */
export function horaMadrid(instante: string): string {
  return instanteMadrid(new Date(instante)).slice(11, 16);
}
