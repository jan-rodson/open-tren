import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { Trazados } from "@/lib/mapa";
import { fetchAllRows } from "@/lib/paginacion";
import { Circulacion, ClaveTren, Horario, Observacion, Posicion } from "@/types/train";

/** La ingesta renueva las posiciones cada 30 segundos. */
export const INTERVALO_MAPA_MS = 30 * 1000;

export interface DetalleTren {
  circulacion: Circulacion | null;
  horarios: Horario[];
  observaciones: Observacion[];
}

/** Última posición de cada vehículo en circulación. */
export function usePosiciones() {
  return useQuery({
    queryKey: ["posiciones"],
    refetchInterval: INTERVALO_MAPA_MS,
    queryFn: () =>
      fetchAllRows<Posicion>(
        supabase.from("posiciones").select("*, circulaciones(*, rutas(*))").order("vehiculo_id"),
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

/** Trazados de las vías. Pesan unos 250 KB y no cambian: solo se piden al elegir un tren. */
export function useTrazados(activo: boolean) {
  return useQuery({
    queryKey: ["trazados"],
    enabled: activo,
    staleTime: Infinity,
    queryFn: async (): Promise<Trazados> => {
      const respuesta = await fetch("/trazados.json");
      if (!respuesta.ok) throw new Error(`Trazados no disponibles: ${respuesta.status}`);
      const { tramos } = (await respuesta.json()) as { tramos: Trazados };
      return tramos;
    },
  });
}
