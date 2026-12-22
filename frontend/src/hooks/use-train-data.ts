import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { rangoConsulta } from "@/lib/fechas";
import { fetchAllRows, PAGE_SIZE } from "@/lib/paginacion";
import { Circulacion, Filters, Ruta } from "@/types/train";

/**
 * Cada cuánto se recargan los datos con la página abierta. También hace avanzar qué trenes «han
 * salido» y, al pasar la medianoche, el día en que acaba la consulta.
 */
export const INTERVALO_RECARGA_MS = 5 * 60 * 1000;

export function useRutas() {
  return useQuery({
    queryKey: ["rutas"],
    queryFn: async (): Promise<Ruta[]> => {
      return fetchAllRows<Ruta>(supabase.from("rutas").select("*").order("route_id"));
    },
  });
}

async function getFilteredRouteIds(filters: Filters): Promise<string[] | null> {
  const needsRouteFilter = filters.origen || filters.destino || (filters.tipoServicio && filters.tipoServicio !== "all");
  if (!needsRouteFilter) return null;

  let query = supabase.from("rutas").select("route_id");
  if (filters.origen) query = query.eq("origen_nombre", filters.origen);
  if (filters.destino) query = query.eq("destino_nombre", filters.destino);
  if (filters.tipoServicio && filters.tipoServicio !== "all") query = query.eq("tipo_servicio", filters.tipoServicio);

  const { data, error } = await query;
  if (error) throw error;
  return data?.map((r) => r.route_id) ?? [];
}

/** Trenes del periodo que cumplen los filtros y de los que hay datos, más los cancelados. */
export function useCirculaciones(filters: Filters) {
  return useQuery({
    queryKey: ["circulaciones", filters],
    refetchInterval: INTERVALO_RECARGA_MS,
    queryFn: async () => {
      // Pre-filter route_ids on the server
      const routeIds = await getFilteredRouteIds(filters);

      // If filters matched no routes, return empty
      if (routeIds !== null && routeIds.length === 0) return [];

      const { desde, hasta } = rangoConsulta(filters);
      const allData: Circulacion[] = [];
      let from = 0;
      let hasMore = true;

      while (hasMore) {
        let query = supabase
          .from("circulaciones")
          .select("*, rutas!inner(*)")
          .gte("fecha", desde)
          .lte("fecha", hasta)
          // Del resto no se sabe nada: contarlos como puntuales falsearía las cifras.
          .or("con_datos.is.true,cancelado.is.true");

        if (routeIds !== null) {
          query = query.in("route_id", routeIds);
        }

        // Sin un orden estable, las páginas podrían repetir u omitir filas.
        const { data, error } = await query
          .order("codigo_tren")
          .order("fecha")
          .range(from, from + PAGE_SIZE - 1);
        if (error) throw error;
        if (data) allData.push(...(data as Circulacion[]));
        hasMore = data?.length === PAGE_SIZE;
        from += PAGE_SIZE;
      }

      return allData;
    },
  });
}
