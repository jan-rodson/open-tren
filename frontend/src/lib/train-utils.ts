import { CirculacionComputed, Filters, Ruta, Viaje } from "@/types/train";

const MS_MINUTO = 60 * 1000;

/** Número comercial, el que figura en el billete: el código le añade una cifra para la variante. */
export function numeroComercial(codigo: string): string {
  return codigo.slice(0, 5);
}

/** Identificador de un tren en un día, para usarlo como clave. */
export function idTren({ codigo_tren, fecha }: { codigo_tren: string; fecha: string | null }): string {
  return `${codigo_tren}-${fecha}`;
}

/** Si se busca un tren concreto o un trayecto: entonces interesan también los que no tienen datos. */
export function esBusqueda({ numero, origen, destino }: Filters): boolean {
  return Boolean(numero || origen || destino);
}

/** Si hay algún filtro además del periodo. */
export function hayFiltros(filters: Filters): boolean {
  return esBusqueda(filters) || Boolean(filters.tipoServicio);
}

export function computeFields(v: Viaje, rutas: Ruta | null, ahora: Date): CirculacionComputed {
  const delayMin = (v.delay_segundos ?? 0) / 60;
  const trayecto = (Date.parse(v.llegada) - Date.parse(v.salida)) / MS_MINUTO;
  const pct = trayecto > 0 ? (delayMin / trayecto) * 100 : 0;

  return {
    ...v,
    rutas,
    delay_minutos: Math.round(delayMin * 10) / 10,
    delay_pct_trayecto: Math.round(pct * 10) / 10,
    ha_salido: Date.parse(v.salida) <= ahora.getTime(),
    ha_llegado: Date.parse(v.llegada) + delayMin * MS_MINUTO <= ahora.getTime(),
  };
}

/**
 * Separa lo que cuenta en las métricas de puntualidad de lo que no.
 *
 * - `medidos`: trenes con datos cuya salida programada ya ha pasado. Uno que aún no ha salido no es
 *   puntual, y uno del que Renfe no informa, tampoco se sabe.
 * - `cancelados`: no son puntuales ni llegan tarde; se cuentan aparte, hayan debido salir o no.
 */
export function clasificar(circulaciones: CirculacionComputed[]): {
  medidos: CirculacionComputed[];
  cancelados: CirculacionComputed[];
} {
  return {
    medidos: circulaciones.filter((c) => c.delay_segundos !== null && c.ha_salido && !c.cancelado),
    cancelados: circulaciones.filter((c) => c.cancelado),
  };
}

export function getDelaySeverity(delayMin: number): "ok" | "warn" | "severe" {
  if (delayMin <= 2) return "ok";
  if (delayMin <= 10) return "warn";
  return "severe";
}
