import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { Circulacion, Filters, Ruta } from "@/types/train";

const PAGE_SIZE = 1000;

/** Parte de una consulta de supabase-js que se puede paginar con `range`. */
interface ConsultaPaginada<T> {
  range(from: number, to: number): PromiseLike<{ data: T[] | null; error: unknown }>;
}

async function fetchAllRows<T>(queryBuilder: ConsultaPaginada<T>): Promise<T[]> {
  const allData: T[] = [];
  let from = 0;
  let hasMore = true;

  while (hasMore) {
    const { data, error } = await queryBuilder.range(from, from + PAGE_SIZE - 1);
    if (error) throw error;
    if (data) allData.push(...data);
    hasMore = data?.length === PAGE_SIZE;
    from += PAGE_SIZE;
  }

  return allData;
}

export function useRutas() {
  return useQuery({
    queryKey: ["rutas"],
    queryFn: async (): Promise<Ruta[]> => {
      return fetchAllRows<Ruta>(supabase.from("rutas").select("*"));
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

export function useCirculaciones(filters: Filters) {
  return useQuery({
    queryKey: ["circulaciones", filters],
    queryFn: async () => {
      // Pre-filter route_ids on the server
      const routeIds = await getFilteredRouteIds(filters);

      // If filters matched no routes, return empty
      if (routeIds !== null && routeIds.length === 0) return [];

      const allData: Circulacion[] = [];
      let from = 0;
      let hasMore = true;

      while (hasMore) {
        let query = supabase
          .from("circulaciones")
          .select("*, rutas!inner(*)");

        if (routeIds !== null) {
          query = query.in("route_id", routeIds);
        }
        if (filters.fechaDesde) {
          query = query.gte("fecha", filters.fechaDesde.toISOString().split("T")[0]);
        }
        if (filters.fechaHasta) {
          query = query.lte("fecha", filters.fechaHasta.toISOString().split("T")[0]);
        }

        query = query.range(from, from + PAGE_SIZE - 1);
        const { data, error } = await query;
        if (error) throw error;
        if (data) allData.push(...(data as Circulacion[]));
        hasMore = data?.length === PAGE_SIZE;
        from += PAGE_SIZE;
      }

      return allData;
    },
  });
}
