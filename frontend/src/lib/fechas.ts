import { format, parseISO, subDays } from "date-fns";
import { es } from "date-fns/locale";
import { Filtros } from "@/tipos";

type Periodo = Pick<Filtros, "fechaDesde" | "fechaHasta">;

/**
 * Fecha de calendario `YYYY-MM-DD` tal y como la eligió el usuario.
 *
 * No usar `toISOString()`: convierte a UTC y en España la medianoche local cae en el día anterior.
 */
export function fechaLocalISO(fecha: Date): string {
  return format(fecha, "yyyy-MM-dd");
}

// El formato sueco es `YYYY-MM-DD HH:MM:SS`. Se crea una vez: hacerlo para cada tren bloquea la página.
const EN_MADRID = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Madrid",
  dateStyle: "short",
  timeStyle: "medium",
});

/** Instante en hora de Madrid, `YYYY-MM-DDTHH:MM:SS`: la zona de los horarios de Renfe. */
export function instanteMadrid(instante: Date): string {
  return EN_MADRID.format(instante).replace(" ", "T");
}

/** Días que se consultan si no se elige fecha inicial: todo el histórico tardaría demasiado. */
const DIAS_POR_DEFECTO = 30;

/**
 * Rango de fechas que se consulta, ambos extremos incluidos.
 *
 * La base contiene también los viajes programados de los próximos días: si no se elige fecha
 * final, el rango acaba hoy (o en la fecha inicial, si es futura). Sin fecha inicial abarca los
 * últimos `DIAS_POR_DEFECTO` días.
 */
export function rangoConsulta(
  { fechaDesde, fechaHasta }: Periodo,
  ahora: Date = new Date(),
): { desde: string; hasta: string } {
  const desde = fechaDesde ? fechaLocalISO(fechaDesde) : null;
  const hoy = instanteMadrid(ahora).slice(0, 10);
  const final = desde !== null && desde > hoy ? desde : hoy;
  const hasta = fechaHasta ? fechaLocalISO(fechaHasta) : final;
  return { desde: desde ?? fechaLocalISO(subDays(parseISO(hasta), DIAS_POR_DEFECTO - 1)), hasta };
}

/** El periodo elegido, tal como se muestra: «Últimos 30 días» o «17 feb – 13 mar 2026». */
export function textoPeriodo({ fechaDesde, fechaHasta }: Periodo): string {
  if (!fechaDesde) return `Últimos ${DIAS_POR_DEFECTO} días`;
  const dia = (fecha: Date, formato: string) => format(fecha, formato, { locale: es });
  if (!fechaHasta) return `Desde ${dia(fechaDesde, "dd MMM yyyy")}`;
  if (fechaLocalISO(fechaDesde) === fechaLocalISO(fechaHasta)) return dia(fechaDesde, "dd MMM yyyy");
  return `${dia(fechaDesde, "dd MMM")} – ${dia(fechaHasta, "dd MMM yyyy")}`;
}

/** «21/12/2026», de una fecha `YYYY-MM-DD`. */
export function fechaCorta(fecha: string): string {
  return fecha.split("-").reverse().join("/");
}

/** Hora de Madrid, `HH:MM`. */
export function horaMadrid(instante: string | Date): string {
  return instanteMadrid(new Date(instante)).slice(11, 16);
}
