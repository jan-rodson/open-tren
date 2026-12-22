import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { rangoConsulta } from "@/lib/fechas";
import { fetchAllRows } from "@/lib/paginacion";
import { Filters, Parada, RetrasoTramo, Ruta, Viaje } from "@/types/train";

/**
 * Cada cuánto se recargan los datos con la página abierta. También hace avanzar qué trenes «han
 * salido» y, al pasar la medianoche, el día en que acaba la consulta.
 */
export const INTERVALO_RECARGA_MS = 5 * 60 * 1000;

/** nginx solo deja pasar peticiones GET, que además puede guardar en caché. */
const SOLO_LECTURA = { get: true };

export function useRutas() {
  return useQuery({
    queryKey: ["rutas"],
    queryFn: async (): Promise<Ruta[]> => {
      return fetchAllRows<Ruta>(supabase.from("rutas").select("*").order("route_id"));
    },
  });
}

/** Nombre y situación de todas las paradas. */
export function useParadas() {
  return useQuery({
    queryKey: ["paradas"],
    staleTime: Infinity,
    queryFn: () =>
      fetchAllRows<Parada>(
        supabase.from("paradas").select("parada_id, nombre, latitud, longitud").order("parada_id"),
      ),
  });
}

/** Paradas a las que se puede ir en un solo tren desde el origen elegido, en ese periodo. */
export function useDestinos({ origen, fechaDesde, fechaHasta }: Filters) {
  const { desde, hasta } = rangoConsulta({ fechaDesde, fechaHasta });
  return useQuery({
    queryKey: ["destinos", origen?.parada_id, desde, hasta],
    enabled: origen !== null,
    queryFn: async () => {
      const { data, error } = await supabase.rpc(
        "destinos_desde",
        { p_origen: origen!.parada_id, p_desde: desde, p_hasta: hasta },
        SOLO_LECTURA,
      );
      if (error) throw error;
      return new Set(data);
    },
  });
}

/** Resultado de una búsqueda. */
export interface Busqueda {
  trenes: Viaje[];
  /** Retraso medio de cada tramo de vía de los trayectos encontrados. */
  tramos: RetrasoTramo[];
}

/** Trenes del periodo que cumplen los filtros y retraso de los tramos que recorren. */
export function useBusqueda(filters: Filters) {
  return useQuery({
    queryKey: ["busqueda", filters],
    refetchInterval: INTERVALO_RECARGA_MS,
    queryFn: async (): Promise<Busqueda> => {
      const { desde, hasta } = rangoConsulta(filters);
      const { data, error } = await supabase.rpc(
        "buscar_trenes",
        {
          p_desde: desde,
          p_hasta: hasta,
          p_origen: filters.origen?.parada_id,
          p_destino: filters.destino?.parada_id,
          p_tipo: filters.tipoServicio ?? undefined,
          p_numero: filters.numero ?? undefined,
        },
        SOLO_LECTURA,
      );
      if (error) throw error;
      return data as unknown as Busqueda;
    },
  });
}
