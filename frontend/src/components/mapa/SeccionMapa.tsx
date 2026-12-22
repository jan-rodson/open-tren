import { useEffect, useMemo, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import { Skeleton } from "@/components/ui/skeleton";
import { useDetalleTren, usePosiciones, useTrazados } from "@/hooks/use-mapa-data";
import { instanteMadrid } from "@/lib/fechas";
import {
  filtrarPosiciones,
  posicionesRecientes,
  seguirParadas,
  severidadPosicion,
  tramosRecorrido,
} from "@/lib/mapa";
import { ClaveTren, Filters, Posicion } from "@/types/train";
import { ListaTrenes } from "./ListaTrenes";
import { MapaTrenes } from "./MapaTrenes";
import { PanelTren } from "./PanelTren";
import { SEVERIDADES } from "./severidad";

const SIN_POSICIONES: Posicion[] = [];

/** Lleva la página hasta el mapa cuando se elige un tren desde otra parte, como la tabla. */
function useMostrarAlElegir(clave: string | null) {
  const seccion = useRef<HTMLElement>(null);
  useEffect(() => {
    const posicion = seccion.current?.getBoundingClientRect();
    if (clave && posicion && (posicion.bottom < 0 || posicion.top > window.innerHeight)) {
      seccion.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [clave]);
  return seccion;
}

/**
 * Trenes en circulación ahora mismo y recorrido del tren elegido, que va en la URL.
 *
 * Aplica los filtros del dashboard salvo el de fechas: el mapa es siempre del momento actual.
 */
export default function SeccionMapa({ filters }: { filters: Filters }) {
  const [params, setParams] = useSearchParams();
  const codigo = params.get("tren");
  const fecha = params.get("fecha");
  const seleccion = useMemo(
    () => (codigo && fecha ? { codigo_tren: codigo, fecha } : null),
    [codigo, fecha],
  );
  const seleccionar = ({ codigo_tren, fecha }: ClaveTren) => setParams({ tren: codigo_tren, fecha });
  const seccion = useMostrarAlElegir(seleccion && `${codigo}-${fecha}`);

  const { data: posiciones = SIN_POSICIONES, dataUpdatedAt, isLoading, isError } = usePosiciones();
  const detalle = useDetalleTren(seleccion);
  const trazados = useTrazados(seleccion !== null);

  const recientes = useMemo(
    () => posicionesRecientes(posiciones, new Date(dataUpdatedAt)),
    [posiciones, dataUpdatedAt],
  );
  const visibles = useMemo(() => filtrarPosiciones(recientes, filters), [recientes, filters]);
  // El tren elegido se ve siempre, aunque no cumpla los filtros.
  const enMapa = useMemo(() => {
    const elegido = recientes.find((p) => p.codigo_tren === codigo && p.fecha === fecha);
    return elegido && !visibles.includes(elegido) ? [...visibles, elegido] : visibles;
  }, [recientes, visibles, codigo, fecha]);

  const paradas = useMemo(
    () =>
      detalle.data
        ? seguirParadas(detalle.data.horarios, detalle.data.observaciones, new Date(detalle.dataUpdatedAt))
        : [],
    [detalle.data, detalle.dataUpdatedAt],
  );
  // Sin trazados (cargando o con error) se dibujan rectas entre paradas.
  const cancelado = detalle.data?.circulacion?.cancelado ?? false;
  const tramos = useMemo(() => {
    const recorrido = tramosRecorrido(paradas, trazados.data ?? {});
    return cancelado ? recorrido.map((tramo) => ({ ...tramo, recorrido: false })) : recorrido;
  }, [paradas, trazados.data, cancelado]);

  return (
    <section ref={seccion} aria-label="Mapa de trenes" className="px-6 py-5 md:px-10">
      <div className="grid gap-6 lg:h-[640px] lg:grid-cols-[1fr_360px]">
        <div className="flex min-h-0 flex-col gap-3">
          <div className="h-[50vh] overflow-hidden rounded border border-border lg:h-auto lg:min-h-0 lg:flex-1">
            <MapaTrenes
              posiciones={enMapa}
              seleccion={seleccion}
              paradas={paradas}
              tramos={tramos}
              onSeleccionar={seleccionar}
            />
          </div>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
            {SEVERIDADES.map(({ nivel, nombre, color, radio }) => (
              <li key={nombre} className="flex items-center gap-1.5">
                <span className="rounded-full" style={{ backgroundColor: color, width: radio * 2, height: radio * 2 }} />
                {nombre}: {visibles.filter((p) => severidadPosicion(p) === nivel).length}
              </li>
            ))}
            {seleccion && <li>En claro, lo que falta por recorrer con el retraso previsto</li>}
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
            <div className="space-y-3">
              <div>
                <h2 className="text-lg font-semibold leading-tight">
                  {visibles.length} {visibles.length === 1 ? "tren" : "trenes"} en circulación
                </h2>
                {dataUpdatedAt > 0 && (
                  <p className="mt-1 text-xs text-muted-foreground">
                    Actualizado a las {instanteMadrid(new Date(dataUpdatedAt)).slice(11)}
                  </p>
                )}
              </div>
              {isError && (
                <p role="alert" className="text-sm text-destructive">
                  No se han podido cargar las posiciones. Comprueba la conexión y vuelve a intentarlo.
                </p>
              )}
              {isLoading ? (
                <Skeleton className="h-64 w-full" />
              ) : visibles.length > 0 ? (
                <ListaTrenes posiciones={visibles} onSeleccionar={seleccionar} />
              ) : (
                !isError && (
                  <p className="text-sm text-muted-foreground">
                    {recientes.length > 0
                      ? "Ningún tren en circulación coincide con los filtros."
                      : "Ahora mismo no hay trenes con posición conocida. De madrugada apenas circulan."}
                  </p>
                )
              )}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
