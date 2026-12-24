import { useMemo } from "react";
import { useDetalleTren, usePosiciones, useTrazados } from "@/hooks/use-mapa";
import { elegirTren, useTrenElegido } from "@/hooks/use-direccion";
import { instanteMadrid, rangoConsulta, textoPeriodo } from "@/lib/fechas";
import {
  franjaPosicion,
  posicionesRecientes,
  seguirParadas,
  tramosRecorrido,
  tramosRed,
} from "@/lib/mapa";
import { esBusqueda, hayFiltros, idTren } from "@/lib/trenes";
import { Filtros, Parada, Posicion, RetrasoTramo, Tren } from "@/tipos";
import { ASPECTOS } from "./aspecto";
import { MapaTrenes } from "./MapaTrenes";
import { PanelTren } from "./PanelTren";
import { PanelTrenes } from "./PanelTrenes";

const SIN_POSICIONES: Posicion[] = [];

interface SeccionMapaProps {
  filtros: Filtros;
  /** Trenes del periodo que cumplen los filtros. */
  trenes: Tren[];
  /** Retraso medio en los tramos que recorren esos trenes. */
  tramos: RetrasoTramo[];
  /** Todas las paradas de la red. */
  paradas: Parada[];
  cargando: boolean;
}

/**
 * Mapa y lista de trenes, con los filtros de la página.
 *
 * Las líneas son el retraso medio de cada tramo en el periodo y los puntos, los trenes que circulan
 * ahora mismo, si el periodo incluye hoy. Al elegir un tren solo se ve el suyo.
 */
export default function SeccionMapa({ filtros, trenes, tramos, paradas, cargando }: SeccionMapaProps) {
  const seleccion = useTrenElegido();

  const { desde, hasta } = rangoConsulta(filtros);
  const hoy = instanteMadrid(new Date()).slice(0, 10);
  const incluyeHoy = desde <= hoy && hoy <= hasta;

  const { data: posiciones = SIN_POSICIONES, dataUpdatedAt, ...estado } = usePosiciones(incluyeHoy);
  const detalle = useDetalleTren(seleccion);
  const trazados = useTrazados();

  const recientes = useMemo(
    () => (incluyeHoy ? posicionesRecientes(posiciones, new Date(dataUpdatedAt)) : SIN_POSICIONES),
    [incluyeHoy, posiciones, dataUpdatedAt],
  );
  const encontrados = useMemo(() => new Map(trenes.map((t) => [idTren(t), t])), [trenes]);
  const filtrado = hayFiltros(filtros);
  const buscando = esBusqueda(filtros);
  const visibles = useMemo(() => {
    if (!filtrado) return recientes;
    // El tren puede seguir más allá del trayecto encontrado, o no haberlo empezado: eso último
    // solo interesa a quien lo está esperando.
    return recientes.filter((p) => {
      const viaje = encontrados.get(idTren(p));
      return viaje && !viaje.ha_llegado && (viaje.ha_salido || buscando);
    });
  }, [filtrado, buscando, recientes, encontrados]);
  // La URL puede llevar otro de los números del tren.
  const elegido = useMemo(
    () => seleccion && { ...seleccion, codigo_tren: detalle.data?.circulacion?.codigo_tren ?? seleccion.codigo_tren },
    [seleccion, detalle.data],
  );
  // El tren elegido se ve siempre, aunque no cumpla los filtros.
  const enMapa = useMemo(() => {
    const suya = elegido && recientes.find((p) => idTren(p) === idTren(elegido));
    return suya && !visibles.includes(suya) ? [...visibles, suya] : visibles;
  }, [recientes, visibles, elegido]);

  // Se espera a los trazados para no pintar antes toda la red en línea recta.
  const trazadosListos = !trazados.isPending;
  const red = useMemo(
    () => (trazadosListos ? tramosRed(tramos, paradas, trazados.data ?? {}) : []),
    [trazadosListos, tramos, paradas, trazados.data],
  );
  const seguidas = useMemo(
    () =>
      detalle.data
        ? seguirParadas(detalle.data.horarios, detalle.data.observaciones, new Date(detalle.dataUpdatedAt))
        : [],
    [detalle.data, detalle.dataUpdatedAt],
  );
  const cancelado = detalle.data?.circulacion?.cancelado ?? false;
  const recorrido = useMemo(() => {
    const suyo = tramosRecorrido(seguidas, trazados.data ?? {});
    return cancelado ? suyo.map((tramo) => ({ ...tramo, recorrido: false })) : suyo;
  }, [seguidas, trazados.data, cancelado]);

  const { numero, origen, destino, tipoServicio } = filtros;
  const filtro = filtrado ? [numero, origen?.parada_id, destino?.parada_id, tipoServicio].join("|") : null;
  const periodo = textoPeriodo(filtros);

  return (
    <section aria-label="Mapa de trenes" className="px-6 py-5 md:px-10">
      <div className="grid gap-6 lg:h-[640px] lg:grid-cols-[1fr_360px]">
        <div className="flex min-h-0 flex-col gap-3">
          <div className="h-[50vh] overflow-hidden rounded border border-border lg:h-auto lg:min-h-0 lg:flex-1">
            <MapaTrenes
              red={red}
              filtro={filtro}
              posiciones={enMapa}
              seleccion={elegido}
              paradas={seguidas}
              tramos={recorrido}
              onSeleccionar={elegirTren}
            />
          </div>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
            <li>Minutos de retraso</li>
            {ASPECTOS.filter(({ franja }) => incluyeHoy || franja !== null).map(({ franja, nombre, color, radio }) => (
              <li key={nombre} className="flex items-center gap-1.5">
                <span className="rounded-full" style={{ backgroundColor: color, width: radio * 2, height: radio * 2 }} />
                {nombre}
                {incluyeHoy && `: ${visibles.filter((p) => franjaPosicion(p) === franja).length}`}
              </li>
            ))}
            <li>
              {seleccion
                ? "En claro, lo que falta por recorrer con el retraso previsto"
                : `Líneas: retraso medio (${periodo.toLowerCase()})${incluyeHoy ? " · Puntos: trenes ahora" : ""}`}
            </li>
          </ul>
        </div>

        <div className="max-h-[60vh] overflow-y-auto pr-2 lg:max-h-none lg:min-h-0">
          {elegido ? (
            <PanelTren
              tren={elegido}
              detalle={detalle.data}
              paradas={seguidas}
              viaje={encontrados.get(idTren(elegido))}
              hayError={detalle.isError}
              onVolver={() => elegirTren(null)}
            />
          ) : (
            <PanelTrenes
              enMarcha={
                incluyeHoy
                  ? {
                      posiciones: visibles,
                      actualizado: new Date(dataUpdatedAt),
                      cargando: estado.isLoading,
                      hayError: estado.isError,
                    }
                  : null
              }
              periodo={{ nombre: periodo, trenes, cargando }}
              encontrados={encontrados}
              filtros={filtros}
              onSeleccionar={elegirTren}
            />
          )}
        </div>
      </div>
    </section>
  );
}
