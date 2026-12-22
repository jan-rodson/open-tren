import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { INTERVALO_RECARGA_MS } from "@/hooks/use-train-data";
import { rangoConsulta } from "@/lib/fechas";
import { Trazados } from "@/lib/mapa";
import { fetchAllRows } from "@/lib/paginacion";
import {
  Circulacion,
  ClaveTren,
  Filters,
  Horario,
  Observacion,
  Parada,
  Posicion,
  RetrasoTramo,
} from "@/types/train";

/** La ingesta renueva las posiciones cada 30 segundos. */
export const INTERVALO_MAPA_MS = 30 * 1000;

export interface DetalleTren {
  circulacion: Circulacion | null;
  horarios: Horario[];
  observaciones: Observacion[];
}

/** Última posición de cada vehículo en circulación. */
export function usePosiciones(activo: boolean) {
  return useQuery({
    queryKey: ["posiciones"],
    enabled: activo,
    refetchInterval: INTERVALO_MAPA_MS,
    queryFn: () =>
      fetchAllRows<Posicion>(
        supabase.from("posiciones").select("*, circulaciones(*, rutas(*))").order("vehiculo_id"),
      ),
  });
}

/** Retraso medio de cada tramo de la red en el periodo y con los filtros elegidos. */
export function useRetrasosTramo(filters: Filters) {
  return useQuery({
    queryKey: ["retrasos-tramo", filters],
    refetchInterval: INTERVALO_RECARGA_MS,
    queryFn: () => {
      const { desde, hasta } = rangoConsulta(filters);
      return fetchAllRows<RetrasoTramo>(
        supabase
          .rpc("retraso_por_tramo", {
            p_desde: desde,
            p_hasta: hasta,
            p_origen: filters.origen ?? undefined,
            p_destino: filters.destino ?? undefined,
            p_tipo: filters.tipoServicio ?? undefined,
          })
          .order("parada_a")
          .order("parada_b"),
      );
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

/** Horario por paradas y retrasos observados de un tren en un día. */
export function useDetalleTren(clave: ClaveTren | null) {
  return useQuery({
    queryKey: ["detalle-tren", clave],
    enabled: clave !== null,
    refetchInterval: INTERVALO_MAPA_MS,
    queryFn: async (): Promise<DetalleTren> => {
      const { codigo_tren, fecha } = clave!;
      const [circulacion, horarios, observaciones] = await Promise.all([
        supabase
          .from("circulaciones")
          .select("*, rutas(*)")
          .eq("codigo_tren", codigo_tren)
          .eq("fecha", fecha)
          .maybeSingle(),
        supabase
          .from("horarios")
          .select("orden, parada_id, llegada, salida, paradas(*)")
          .eq("codigo_tren", codigo_tren)
          .eq("fecha", fecha)
          .order("orden"),
        supabase
          .from("observaciones")
          .select("capturado_en, parada_id, delay_segundos")
          .eq("codigo_tren", codigo_tren)
          .eq("fecha", fecha)
          .order("capturado_en"),
      ]);
      const error = circulacion.error ?? horarios.error ?? observaciones.error;
      if (error) throw error;
      return {
        circulacion: circulacion.data,
        horarios: horarios.data ?? [],
        observaciones: observaciones.data ?? [],
      };
    },
  });
}

/** Trazados de las vías. Pesan unos 250 KB y no cambian: se piden una vez. */
export function useTrazados() {
  return useQuery({
    queryKey: ["trazados"],
    staleTime: Infinity,
    queryFn: async (): Promise<Trazados> => {
      const respuesta = await fetch("/trazados.json");
      if (!respuesta.ok) throw new Error(`Trazados no disponibles: ${respuesta.status}`);
      const { tramos } = (await respuesta.json()) as { tramos: Trazados };
      return tramos;
    },
  });
}
