import { Filtros, Ruta, Tren, TrenMedido, Viaje } from "@/tipos";

/** Número comercial, el que figura en el billete: el código le añade una cifra para la variante. */
export function numeroComercial(codigo: string): string {
  return codigo.slice(0, 5);
}

/** Identificador de un tren en un día, para usarlo como clave. */
export function idTren({ codigo_tren, fecha }: { codigo_tren: string; fecha: string | null }): string {
  return `${codigo_tren}-${fecha}`;
}

/** Si se busca un tren concreto o un trayecto: entonces interesan también los que no tienen datos. */
export function esBusqueda({ numero, origen, destino }: Filtros): boolean {
  return Boolean(numero || origen || destino);
}

/** Si hay algún filtro además del periodo. */
export function hayFiltros(filtros: Filtros): boolean {
  return esBusqueda(filtros) || Boolean(filtros.tipoServicio);
}

/** Añade a un viaje su ruta y si ya ha salido o llegado. */
export function completar(viaje: Viaje, ruta: Ruta | null, ahora: Date): Tren {
  const retraso = (viaje.delay_segundos ?? 0) * 1000;
  return {
    ...viaje,
    ruta,
    ha_salido: Date.parse(viaje.salida) <= ahora.getTime(),
    ha_llegado: Date.parse(viaje.llegada) + retraso <= ahora.getTime(),
  };
}

/**
 * Separa lo que cuenta en las métricas de puntualidad de lo que no.
 *
 * - `medidos`: trenes con datos cuya salida programada ya ha pasado. Uno que aún no ha salido no es
 *   puntual, y uno del que Renfe no informa, tampoco se sabe.
 * - `cancelados`: no son puntuales ni llegan tarde; se cuentan aparte, hayan debido salir o no.
 */
export function clasificar(trenes: Tren[]): { medidos: TrenMedido[]; cancelados: Tren[] } {
  return {
    medidos: trenes.filter((t): t is TrenMedido => t.delay_segundos !== null && t.ha_salido && !t.cancelado),
    cancelados: trenes.filter((t) => t.cancelado),
  };
}

/** Si un tren no es puntual: más de 2 minutos, como en el servidor MCP. */
export function vaTarde({ delay_segundos }: TrenMedido): boolean {
  return delay_segundos > 120;
}

/** Retraso en relación con la duración programada del trayecto, en %. */
export function porcentajeTrayecto({ salida, llegada, delay_segundos }: TrenMedido): number {
  const duracion = (Date.parse(llegada) - Date.parse(salida)) / 1000;
  return duracion > 0 ? (delay_segundos / duracion) * 100 : 0;
}

/** Retraso medio en minutos. */
export function retrasoMedio(trenes: TrenMedido[]): number {
  return media(trenes.map((t) => t.delay_segundos / 60));
}

export function media(valores: number[]): number {
  return valores.reduce((suma, valor) => suma + valor, 0) / valores.length;
}

export type Severidad = "ok" | "warn" | "severe";

/** Nivel de un retraso en minutos enteros. `ok` es el de los trenes puntuales. */
export function severidad(minutos: number): Severidad {
  if (minutos <= 2) return "ok";
  return minutos <= 10 ? "warn" : "severe";
}

const DECIMAL = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 1, signDisplay: "negative" });

/** Número con un decimal como mucho: «8,5». */
export function decimal(valor: number): string {
  return DECIMAL.format(valor);
}

/** Retraso en minutos enteros, tal como se muestra. */
export function textoRetraso(minutos: number): string {
  return minutos > 0 ? `+${minutos} min` : "En hora";
}

export function textoRuta({ origen_nombre, destino_nombre }: Ruta): string {
  return `${origen_nombre} → ${destino_nombre}`;
}
