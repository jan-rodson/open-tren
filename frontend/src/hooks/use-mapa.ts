import { skipToken, useQuery } from "@tanstack/react-query";
import { leer, leerTodas } from "@/lib/api";
import { Trazados } from "@/lib/mapa";
import { Circulacion, ClaveTren, Horario, Observacion, Posicion } from "@/tipos";

/** La ingesta renueva las posiciones cada 30 segundos. */
const INTERVALO_MAPA_MS = 30 * 1000;

const COLUMNAS_CIRCULACION =
  "codigo_tren,delay_segundos,con_datos,cancelado,principal,ruta:rutas(route_id,tipo_servicio,origen_nombre,destino_nombre)";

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
      leerTodas<Posicion>("posiciones", {
        select: `vehiculo_id,codigo_tren,fecha,latitud,longitud,capturado_en,circulacion:circulaciones(${COLUMNAS_CIRCULACION})`,
        order: "vehiculo_id",
      }),
  });
}

/** Horario por paradas y retrasos observados de un tren en un día. Vale cualquiera de sus códigos. */
export function useDetalleTren(clave: ClaveTren | null) {
  return useQuery({
    queryKey: ["detalle-tren", clave],
    refetchInterval: INTERVALO_MAPA_MS,
    queryFn: clave ? () => leerDetalle(clave) : skipToken,
  });
}

async function leerDetalle({ codigo_tren, fecha }: ClaveTren): Promise<DetalleTren> {
  const circulacionesDe = (columna: "codigo_tren" | "principal", codigo: string) =>
    leer<Circulacion[]>("circulaciones", {
      select: COLUMNAS_CIRCULACION,
      [columna]: `eq.${codigo}`,
      fecha: `eq.${fecha}`,
      order: "codigo_tren",
    });

  let [circulacion = null] = await circulacionesDe("codigo_tren", codigo_tren);
  if (circulacion?.principal) {
    [circulacion = null] = await circulacionesDe("codigo_tren", circulacion.principal);
  }
  const codigo = circulacion?.codigo_tren ?? codigo_tren;
  const suyo = { codigo_tren: `eq.${codigo}`, fecha: `eq.${fecha}` };

  const [otrosNumeros, horarios, observaciones] = await Promise.all([
    circulacionesDe("principal", codigo),
    leer<Horario[]>("horarios", {
      select: "orden,llegada,salida,parada:paradas(parada_id,nombre,latitud,longitud)",
      ...suyo,
      order: "orden",
    }),
    leer<Observacion[]>("observaciones", {
      select: "capturado_en,parada_id,delay_segundos",
      ...suyo,
      order: "capturado_en",
    }),
  ]);
  return { circulacion, otrosNumeros, horarios, observaciones };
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
