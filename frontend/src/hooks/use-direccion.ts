import { isValid, parseISO } from "date-fns";
import { useMemo, useSyncExternalStore } from "react";
import { limpiarNumero } from "@/lib/busqueda";
import { fechaLocalISO } from "@/lib/fechas";
import { ClaveTren, Filtros, Parada } from "@/tipos";

// Los filtros y el tren elegido van en la dirección: se pueden compartir y siguen ahí al recargar.

function suscribir(avisar: () => void) {
  window.addEventListener("popstate", avisar);
  return () => window.removeEventListener("popstate", avisar);
}

function useParametros(): URLSearchParams {
  const consulta = useSyncExternalStore(suscribir, () => window.location.search);
  return useMemo(() => new URLSearchParams(consulta), [consulta]);
}

/** Cambia la dirección sin recargar. Con `volver`, el botón de atrás del navegador regresa a la que había. */
function cambiarDireccion(parametros: URLSearchParams, volver: boolean) {
  const consulta = parametros.size > 0 ? `?${parametros}` : "";
  if (consulta === window.location.search) return;
  window.history[volver ? "pushState" : "replaceState"](null, "", window.location.pathname + consulta);
  // El navegador solo avisa al ir atrás, no de los cambios que hace la página.
  window.dispatchEvent(new PopStateEvent("popstate"));
}

/** El tren elegido en el mapa. */
export function useTrenElegido(): ClaveTren | null {
  const parametros = useParametros();
  return useMemo(() => {
    const codigo_tren = parametros.get("tren");
    const fecha = parametros.get("fecha");
    return codigo_tren && fecha ? { codigo_tren, fecha } : null;
  }, [parametros]);
}

export function elegirTren(tren: ClaveTren | null) {
  const parametros = new URLSearchParams(window.location.search);
  parametros.delete("tren");
  parametros.delete("fecha");
  if (tren) {
    parametros.set("tren", tren.codigo_tren);
    parametros.set("fecha", tren.fecha);
  }
  cambiarDireccion(parametros, true);
}

/** Los filtros. De las estaciones solo se guarda el identificador, que hace de nombre hasta que llegan `paradas`. */
export function useFiltros(paradas: Parada[]): Filtros {
  const parametros = useParametros();
  return useMemo(() => {
    const parada = (nombre: string) => {
      const parada_id = parametros.get(nombre);
      return parada_id ? (paradas.find((p) => p.parada_id === parada_id) ?? { parada_id, nombre: parada_id }) : null;
    };
    const dia = (nombre: string) => {
      const fecha = parseISO(parametros.get(nombre) ?? "");
      return isValid(fecha) ? fecha : undefined;
    };
    const fechaDesde = dia("desde");
    return {
      numero: limpiarNumero(parametros.get("numero") ?? "") || null,
      origen: parada("origen"),
      destino: parada("destino"),
      fechaDesde,
      fechaHasta: fechaDesde && dia("hasta"),
      tipoServicio: parametros.get("tipo")?.toUpperCase() || null,
    };
  }, [parametros, paradas]);
}

/** Cambia los filtros. Quita el tren elegido, al que se puede volver: si no, el mapa solo enseñaría ese. */
export function filtrar({ numero, origen, destino, fechaDesde, fechaHasta, tipoServicio }: Filtros) {
  const parametros = new URLSearchParams();
  const poner = (nombre: string, valor: string | null | undefined) => valor && parametros.set(nombre, valor);
  poner("numero", numero);
  poner("origen", origen?.parada_id);
  poner("destino", destino?.parada_id);
  poner("desde", fechaDesde && fechaLocalISO(fechaDesde));
  poner("hasta", fechaHasta && fechaLocalISO(fechaHasta));
  poner("tipo", tipoServicio);
  cambiarDireccion(parametros, new URLSearchParams(window.location.search).has("tren"));
}
