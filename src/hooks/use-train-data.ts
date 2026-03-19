import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { Circulacion, Filters } from "@/types/train";

export function useRutas() {
  return useQuery({
    queryKey: ["rutas"],
    queryFn: async () => {
      const { data, error } = await supabase.from("rutas").select("*");
      if (error) throw error;
      return data;
    },
  });
}

export function useCirculaciones(filters: Filters) {
  return useQuery({
    queryKey: ["circulaciones", filters],
    queryFn: async () => {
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

      const { data, error } = await query;
      if (error) throw error;
      
      // Filter out rows where the joined ruta is null (filtered out by inner conditions)
      const filtered = (data as Circulacion[]).filter((c) => c.rutas !== null);
      return filtered;
    },
  });
}
