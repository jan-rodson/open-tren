import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { useDetalleTren, useParadas, usePosiciones, useRetrasosTramo, useTrazados } from "@/hooks/use-mapa-data";
import { instanteMadrid, rangoConsulta, textoPeriodo } from "@/lib/fechas";
import {
  filtrarPosiciones,
  posicionesRecientes,
  seguirParadas,
  severidadPosicion,
  tramosRecorrido,
  tramosRed,
} from "@/lib/mapa";
import { CirculacionComputed, ClaveTren, Filters, Posicion } from "@/types/train";
import { MapaTrenes } from "./MapaTrenes";
import { PanelTren } from "./PanelTren";
import { PanelTrenes } from "./PanelTrenes";
import { SEVERIDADES } from "./severidad";

const SIN_POSICIONES: Posicion[] = [];

interface SeccionMapaProps {
  filters: Filters;
  /** Trenes del periodo que cumplen los filtros. */
  circulaciones: CirculacionComputed[];
  isLoading: boolean;
}

/**
 * Mapa y lista de trenes, con los filtros del dashboard.
 *
 * Las líneas son el retraso medio de cada tramo en el periodo y los puntos, los trenes que circulan
 * ahora mismo, si el periodo incluye hoy. Al elegir un tren, que va en la URL, solo se ve el suyo.
 */
export default function SeccionMapa({ filters, circulaciones, isLoading }: SeccionMapaProps) {
  const [params, setParams] = useSearchParams();
  const codigo = params.get("tren");
  const fecha = params.get("fecha");
  const seleccion = useMemo(
    () => (codigo && fecha ? { codigo_tren: codigo, fecha } : null),
    [codigo, fecha],
  );
  const seleccionar = ({ codigo_tren, fecha }: ClaveTren) => setParams({ tren: codigo_tren, fecha });

  const { desde, hasta } = rangoConsulta(filters);
  const hoy = instanteMadrid(new Date()).slice(0, 10);
  const incluyeHoy = desde <= hoy && hoy <= hasta;

  const { data: posiciones = SIN_POSICIONES, dataUpdatedAt, ...estado } = usePosiciones(incluyeHoy);
  const detalle = useDetalleTren(seleccion);
  const retrasos = useRetrasosTramo(filters);
  const paradasRed = useParadas();
  const trazados = useTrazados();

  const recientes = useMemo(
    () => (incluyeHoy ? posicionesRecientes(posiciones, new Date(dataUpdatedAt)) : SIN_POSICIONES),
    [incluyeHoy, posiciones, dataUpdatedAt],
  );
  const visibles = useMemo(() => filtrarPosiciones(recientes, filters), [recientes, filters]);
  // El tren elegido se ve siempre, aunque no cumpla los filtros.
  const enMapa = useMemo(() => {
    const elegido = recientes.find((p) => p.codigo_tren === codigo && p.fecha === fecha);
    return elegido && !visibles.includes(elegido) ? [...visibles, elegido] : visibles;
  }, [recientes, visibles, codigo, fecha]);

  // Se espera a los trazados para no pintar antes toda la red en línea recta.
  const trazadosListos = !trazados.isPending;
  const red = useMemo(
    () => (trazadosListos ? tramosRed(retrasos.data ?? [], paradasRed.data ?? [], trazados.data ?? {}) : []),
    [trazadosListos, retrasos.data, paradasRed.data, trazados.data],
  );
  const paradas = useMemo(
    () =>
      detalle.data
        ? seguirParadas(detalle.data.horarios, detalle.data.observaciones, new Date(detalle.dataUpdatedAt))
        : [],
    [detalle.data, detalle.dataUpdatedAt],
  );
  const cancelado = detalle.data?.circulacion?.cancelado ?? false;
  const tramos = useMemo(() => {
    const recorrido = tramosRecorrido(paradas, trazados.data ?? {});
    return cancelado ? recorrido.map((tramo) => ({ ...tramo, recorrido: false })) : recorrido;
  }, [paradas, trazados.data, cancelado]);

  const { origen, destino, tipoServicio } = filters;
  const filtro = [origen, destino, tipoServicio].some(Boolean)
    ? [origen, destino, tipoServicio].join("|")
    : null;
  const periodo = textoPeriodo(filters);

  return (
    <section aria-label="Mapa de trenes" className="px-6 py-5 md:px-10">
      <div className="grid gap-6 lg:h-[640px] lg:grid-cols-[1fr_360px]">
        <div className="flex min-h-0 flex-col gap-3">
          <div className="h-[50vh] overflow-hidden rounded border border-border lg:h-auto lg:min-h-0 lg:flex-1">
            <MapaTrenes
              red={red}
              filtro={filtro}
              posiciones={enMapa}
              seleccion={seleccion}
              paradas={paradas}
              tramos={tramos}
              onSeleccionar={seleccionar}
            />
          </div>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
            {SEVERIDADES.filter(({ nivel }) => incluyeHoy || nivel !== null).map(({ nivel, nombre, color, radio }) => (
              <li key={nombre} className="flex items-center gap-1.5">
                <span className="rounded-full" style={{ backgroundColor: color, width: radio * 2, height: radio * 2 }} />
                {nombre}
                {incluyeHoy && `: ${visibles.filter((p) => severidadPosicion(p) === nivel).length}`}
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
          {seleccion ? (
            <PanelTren
              tren={seleccion}
              detalle={detalle.data}
              paradas={paradas}
              isError={detalle.isError}
              onVolver={() => setParams({})}
            />
          ) : (
            <PanelTrenes
              enMarcha={
                incluyeHoy
                  ? {
                      posiciones: visibles,
                      actualizado: dataUpdatedAt,
                      isLoading: estado.isLoading,
                      isError: estado.isError,
                    }
                  : null
              }
              periodo={{ nombre: periodo, circulaciones, isLoading }}
              onSeleccionar={seleccionar}
            />
          )}
        </div>
      </div>
    </section>
  );
}
