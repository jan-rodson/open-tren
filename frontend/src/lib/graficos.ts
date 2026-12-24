import { eachDayOfInterval, parseISO } from "date-fns";
import { fechaLocalISO } from "@/lib/fechas";
import { media, porcentajeTrayecto, retrasoMedio, vaTarde } from "@/lib/trenes";
import { Ruta, TrenMedido } from "@/tipos";

/** Aspecto común de los ejes. */
export const EJE = {
  stroke: "hsl(var(--chart-axis))",
  fontSize: 10,
  tickLine: false,
  axisLine: false,
};

export const REJILLA = { stroke: "hsl(var(--chart-grid))", strokeDasharray: "3 3" };

const tipoDe = ({ ruta }: TrenMedido) => ruta?.tipo_servicio ?? "Sin tipo";

/** Tipos de servicio de unos trenes, por orden alfabético. */
export function tiposDe(trenes: TrenMedido[]): string[] {
  return [...new Set(trenes.map(tipoDe))].sort();
}

/** Retraso medio en minutos de cada tipo de servicio; primero, el que más se retrasa. */
export function retrasoPorTipo(trenes: TrenMedido[]): { tipo: string; retraso: number }[] {
  return Array.from(Map.groupBy(trenes, tipoDe), ([tipo, suyos]) => ({ tipo, retraso: retrasoMedio(suyos) })).sort(
    (a, b) => b.retraso - a.retraso,
  );
}

/** Retraso medio de un día. Falta el de los tipos que no circularon. */
export interface Dia {
  fecha: string;
  retraso: Record<string, number>;
}

/**
 * Retraso medio de cada tipo, día a día.
 *
 * Van todos los días entre el primero y el último: los que no tienen datos dejan un hueco a la vista.
 */
export function evolucion(trenes: TrenMedido[]): Dia[] {
  if (trenes.length === 0) return [];
  const porDia = Map.groupBy(trenes, (tren) => tren.fecha);
  const fechas = [...porDia.keys()].sort();
  return eachDayOfInterval({ start: parseISO(fechas[0]), end: parseISO(fechas[fechas.length - 1]) }).map((dia) => {
    const fecha = fechaLocalISO(dia);
    const porTipo = Map.groupBy(porDia.get(fecha) ?? [], tipoDe);
    return {
      fecha,
      retraso: Object.fromEntries(Array.from(porTipo, ([tipo, suyos]) => [tipo, retrasoMedio(suyos)])),
    };
  });
}

/** Trenes con un retraso parecido. */
export interface Intervalo {
  /** `5–9`, en minutos, o `Antes` para los que llegan antes de su hora. */
  nombre: string;
  total: number;
  /** Cuántos hay de cada tipo de servicio. */
  trenes: Record<string, number>;
}

/** Reparte los trenes según su retraso, de 5 en 5 minutos o, si los hay de más de 100, de 10 en 10. */
export function distribucion(trenes: TrenMedido[]): Intervalo[] {
  const minutos = trenes.map((tren) => Math.floor(tren.delay_segundos / 60));
  const ancho = Math.max(...minutos) > 100 ? 10 : 5;
  const grupos = Map.groupBy(trenes, (tren) => Math.max(-1, Math.floor(tren.delay_segundos / 60 / ancho)));
  const primero = Math.min(0, ...grupos.keys());
  return Array.from({ length: Math.max(0, ...grupos.keys()) - primero + 1 }, (_, i) => {
    const desde = (primero + i) * ancho;
    const suyos = grupos.get(primero + i) ?? [];
    return {
      nombre: desde < 0 ? "Antes" : `${desde}–${desde + ancho - 1}`,
      total: suyos.length,
      trenes: Object.fromEntries(Array.from(Map.groupBy(suyos, tipoDe), ([tipo, los]) => [tipo, los.length])),
    };
  });
}

/** Trenes de una misma ruta y cuántos se retrasan. */
export interface Fiabilidad {
  ruta: Ruta | null;
  tipo: string;
  total: number;
  tarde: number;
  /** Retraso medio de los que van tarde, en % de la duración del trayecto. */
  porcentaje: number;
}

/** Primero, la ruta con más trenes retrasados. */
export function fiabilidadRutas(trenes: TrenMedido[]): Fiabilidad[] {
  // Renfe da a veces varios identificadores a la misma ruta: la definen sus extremos y su tipo.
  const grupos = Map.groupBy(trenes, (tren) =>
    [tren.ruta?.origen_nombre, tren.ruta?.destino_nombre, tipoDe(tren)].join("|"),
  );
  return Array.from(grupos.values(), (suyos) => {
    const tarde = suyos.filter(vaTarde);
    return {
      ruta: suyos[0].ruta,
      tipo: tipoDe(suyos[0]),
      total: suyos.length,
      tarde: tarde.length,
      porcentaje: tarde.length > 0 ? media(tarde.map(porcentajeTrayecto)) : 0,
    };
  }).sort((a, b) => b.tarde - a.tarde);
}
