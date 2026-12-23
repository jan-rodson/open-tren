import { useMemo, useSyncExternalStore } from "react";
import { ClaveTren } from "@/tipos";

function suscribir(avisar: () => void) {
  window.addEventListener("popstate", avisar);
  return () => window.removeEventListener("popstate", avisar);
}

/** El tren elegido en el mapa. Va en la dirección, para poder enlazarlo y volver atrás. */
export function useTrenElegido(): ClaveTren | null {
  const consulta = useSyncExternalStore(suscribir, () => window.location.search);
  return useMemo(() => {
    const parametros = new URLSearchParams(consulta);
    const codigo_tren = parametros.get("tren");
    const fecha = parametros.get("fecha");
    return codigo_tren && fecha ? { codigo_tren, fecha } : null;
  }, [consulta]);
}

export function elegirTren(tren: ClaveTren | null) {
  const { pathname, search } = window.location;
  const consulta = tren ? `?${new URLSearchParams({ tren: tren.codigo_tren, fecha: tren.fecha })}` : "";
  if (consulta === search) return;
  window.history.pushState(null, "", pathname + consulta);
  // El navegador solo avisa al volver atrás, no con `pushState`.
  window.dispatchEvent(new PopStateEvent("popstate"));
}
