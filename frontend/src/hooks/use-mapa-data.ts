import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { Trazados } from "@/lib/mapa";
import { fetchAllRows } from "@/lib/paginacion";
import { Circulacion, ClaveTren, Horario, Observacion, Posicion } from "@/types/train";

/** La ingesta renueva las posiciones cada 30 segundos. */
export const INTERVALO_MAPA_MS = 30 * 1000;

export interface DetalleTren {
  circulacion: Circulacion | null;
  /** Los demás números con los que se vende el mismo tren. */
  otrosNumeros: Circulacion[];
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

/** Horario por paradas y retrasos observados de un tren en un día. Vale cualquiera de sus códigos. */
export function useDetalleTren(clave: ClaveTren | null) {
  return useQuery({
    queryKey: ["detalle-tren", clave],
    enabled: clave !== null,
    refetchInterval: INTERVALO_MAPA_MS,
    queryFn: async (): Promise<DetalleTren> => {
      const { codigo_tren, fecha } = clave!;
      const circulacionDe = (codigo: string) =>
        supabase
          .from("circulaciones")
          .select("*, rutas(*)")
          .eq("codigo_tren", codigo)
          .eq("fecha", fecha)
          .maybeSingle();

      let circulacion = await circulacionDe(codigo_tren);
      const principal = circulacion.data?.principal;
      if (principal) circulacion = await circulacionDe(principal);
      const codigo = principal ?? codigo_tren;

      const [otrosNumeros, horarios, observaciones] = await Promise.all([
        supabase
          .from("circulaciones")
          .select("*, rutas(*)")
          .eq("principal", codigo)
          .eq("fecha", fecha)
          .order("codigo_tren"),
        supabase
          .from("horarios")
          .select("orden, parada_id, llegada, salida, paradas(*)")
          .eq("codigo_tren", codigo)
          .eq("fecha", fecha)
          .order("orden"),
        supabase
          .from("observaciones")
          .select("capturado_en, parada_id, delay_segundos")
          .eq("codigo_tren", codigo)
          .eq("fecha", fecha)
          .order("capturado_en"),
      ]);
      const error = circulacion.error ?? otrosNumeros.error ?? horarios.error ?? observaciones.error;
      if (error) throw error;
      return {
        circulacion: circulacion.data,
        otrosNumeros: otrosNumeros.data ?? [],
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
