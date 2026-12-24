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
 * - `medidos`: trenes con datos que ya han llegado. Hasta entonces el retraso puede cambiar, y de los
 *   que Renfe no informa no se sabe.
 * - `cancelados`: no son puntuales ni llegan tarde; se cuentan aparte, hayan debido salir o no.
 */
export function clasificar(trenes: Tren[]): { medidos: TrenMedido[]; cancelados: Tren[] } {
  return {
    medidos: trenes.filter((t): t is TrenMedido => t.delay_segundos !== null && t.ha_llegado && !t.cancelado),
    cancelados: trenes.filter((t) => t.cancelado),
  };
}

/** Franjas de retraso en minutos, con los límites del informe de puntualidad de Renfe. */
export const FRANJAS = [
  { desde: -Infinity, nombre: "Menos de 5" },
  { desde: 5, nombre: "5–14" },
  { desde: 15, nombre: "15–29" },
  { desde: 30, nombre: "30–59" },
  { desde: 60, nombre: "60 o más" },
];

/** Posición en `FRANJAS` de un retraso en minutos. La primera es la de los trenes puntuales. */
export function franja(minutos: number): number {
  return FRANJAS.findLastIndex(({ desde }) => minutos >= desde);
}

/** Si un tren no es puntual: 5 minutos o más, como en el servidor MCP. */
export function vaTarde({ delay_segundos }: TrenMedido): boolean {
  return franja(delay_segundos / 60) > 0;
}

/** Retraso en relación con la duración programada del trayecto, en %. */
export function porcentajeTrayecto({ salida, llegada, delay_segundos }: TrenMedido): number {
  const duracion = (Date.parse(llegada) - Date.parse(salida)) / 1000;
  return duracion > 0 ? (delay_segundos / duracion) * 100 : 0;
}

/** Retraso medio en minutos. Cuenta también los trenes que llegan antes de su hora. */
export function retrasoMedio(trenes: TrenMedido[]): number {
  return media(trenes.map((t) => t.delay_segundos / 60));
}

export function media(valores: number[]): number {
  return valores.reduce((suma, valor) => suma + valor, 0) / valores.length;
}

export function mediana(valores: number[]): number {
  const ordenados = valores.toSorted((a, b) => a - b);
  const mitad = Math.floor(ordenados.length / 2);
  return ordenados.length % 2 ? ordenados[mitad] : (ordenados[mitad - 1] + ordenados[mitad]) / 2;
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
