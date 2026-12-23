import { eachDayOfInterval, parseISO } from "date-fns";
import { fechaLocalISO } from "@/lib/fechas";
import { media, porcentajeTrayecto, retrasoMedio, vaTarde } from "@/lib/trenes";
import { Ruta, TrenMedido } from "@/tipos";

/** Aspecto común de los ejes. */
export const EJE = {
  stroke: "hsl(var(--muted-foreground))",
  fontSize: 12,
  tickLine: false,
  axisLine: false,
};

const TITULO = { fontSize: EJE.fontSize, fill: EJE.stroke };

/** Eje de abajo con título. */
export const ejeX = (value: string) => ({
  ...EJE,
  height: 42,
  label: { ...TITULO, value, position: "insideBottom" as const },
});

/** Eje de la izquierda con título. */
export const ejeY = (value: string) => ({
  ...EJE,
  label: {
    ...TITULO,
    value,
    position: "insideLeft" as const,
    offset: 10,
    angle: -90,
    style: { textAnchor: "middle" as const },
  },
});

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
  /** `10–19`, en minutos, o `Antes` para los que llegan antes de su hora. */
  nombre: string;
  total: number;
  /** Cuántos hay de cada tipo de servicio. */
  trenes: Record<string, number>;
}

const INTERVALOS = ["Antes", "0–9", "10–19", "20–29", "30–39", "40–49", "50–59", "60 o más"];

/** Reparte los trenes según su retraso. Los de una hora o más van juntos: son pocos y están muy repartidos. */
export function distribucion(trenes: TrenMedido[]): Intervalo[] {
  const grupos = Map.groupBy(trenes, ({ delay_segundos }) =>
    Math.min(Math.max(0, Math.floor(delay_segundos / 600) + 1), INTERVALOS.length - 1),
  );
  return INTERVALOS.map((nombre, i) => {
    const suyos = grupos.get(i) ?? [];
    return {
      nombre,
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
