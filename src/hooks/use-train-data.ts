import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { Circulacion, Filters, Ruta } from "@/types/train";

const PAGE_SIZE = 1000;

async function fetchAllRows<T>(queryBuilder: any): Promise<T[]> {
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

export function useCirculaciones(filters: Filters) {
  return useQuery({
    queryKey: ["circulaciones", filters],
    queryFn: async () => {
      const allData: Circulacion[] = [];
      let from = 0;
      let hasMore = true;

      while (hasMore) {
        let query = supabase
          .from("circulaciones")
          .select("*, rutas(*)");

        if (filters.origen) {
          query = query.eq("rutas.origen_nombre", filters.origen);
        }
        if (filters.destino) {
          query = query.eq("rutas.destino_nombre", filters.destino);
        }
        if (filters.fechaDesde) {
          query = query.gte("fecha", filters.fechaDesde.toISOString().split("T")[0]);
        }
        if (filters.fechaHasta) {
          query = query.lte("fecha", filters.fechaHasta.toISOString().split("T")[0]);
        }
        if (filters.tipoServicio && filters.tipoServicio !== "all") {
          query = query.eq("rutas.tipo_servicio", filters.tipoServicio);
        }

        query = query.range(from, from + PAGE_SIZE - 1);
        const { data, error } = await query;
        if (error) throw error;
        if (data) allData.push(...(data as Circulacion[]));
        hasMore = data?.length === PAGE_SIZE;
        from += PAGE_SIZE;
      }

      return allData.filter((c) => c.rutas !== null);
    },
  });
}
