import { skipToken, useQuery } from "@tanstack/react-query";
import { leer, leerTodas } from "@/lib/api";
import { rangoConsulta } from "@/lib/fechas";
import { Filtros, Parada, RetrasoTramo, Ruta, Viaje } from "@/tipos";

/**
 * Cada cuánto se recargan los datos con la página abierta. También hace avanzar qué trenes «han
 * salido» y, al pasar la medianoche, el día en que acaba la consulta.
 */
export const INTERVALO_RECARGA_MS = 5 * 60 * 1000;

/** Rutas por su identificador. */
export function useRutas() {
  return useQuery({
    queryKey: ["rutas"],
    queryFn: async () => {
      const rutas = await leerTodas<Ruta>("rutas", {
        select: "route_id,tipo_servicio,origen_nombre,destino_nombre",
        order: "route_id",
      });
      return new Map(
        // Renfe escribe el mismo tipo de varias formas: «Regional» y «REGIONAL».
        rutas.map((ruta) => [ruta.route_id, { ...ruta, tipo_servicio: ruta.tipo_servicio.toUpperCase() }]),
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
      leerTodas<Parada>("paradas", { select: "parada_id,nombre,latitud,longitud", order: "parada_id" }),
  });
}

/** Paradas a las que se puede ir en un solo tren desde el origen elegido, en ese periodo. */
export function useDestinos({ origen, fechaDesde, fechaHasta }: Filtros) {
  const { desde, hasta } = rangoConsulta({ fechaDesde, fechaHasta });
  return useQuery({
    queryKey: ["destinos", origen?.parada_id, desde, hasta],
    queryFn: origen
      ? async () =>
          new Set(
            await leer<string[]>("rpc/destinos_desde", {
              p_origen: origen.parada_id,
              p_desde: desde,
              p_hasta: hasta,
            }),
          )
      : skipToken,
  });
}

/** Resultado de una búsqueda. */
interface Busqueda {
  trenes: Viaje[];
  /** Retraso medio de cada tramo de vía de los trayectos encontrados. */
  tramos: RetrasoTramo[];
}

/** Trenes del periodo que cumplen los filtros y retraso de los tramos que recorren. */
export function useBusqueda(filtros: Filtros) {
  return useQuery({
    // Sin los nombres de las estaciones, que pueden llegar después: se buscaría dos veces.
    queryKey: ["busqueda", { ...filtros, origen: filtros.origen?.parada_id, destino: filtros.destino?.parada_id }],
    refetchInterval: INTERVALO_RECARGA_MS,
    queryFn: () => {
      const { desde, hasta } = rangoConsulta(filtros);
      return leer<Busqueda>("rpc/buscar_trenes", {
        p_desde: desde,
        p_hasta: hasta,
        p_origen: filtros.origen?.parada_id,
        p_destino: filtros.destino?.parada_id,
        p_tipo: filtros.tipoServicio,
        p_numero: filtros.numero,
      });
    },
  });
}
