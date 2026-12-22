import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Header } from "@/components/dashboard/Header";
import { ListaTrenes } from "@/components/mapa/ListaTrenes";
import { MapaTrenes } from "@/components/mapa/MapaTrenes";
import { PanelTren } from "@/components/mapa/PanelTren";
import { SEVERIDADES } from "@/components/mapa/severidad";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useDetalleTren, usePosiciones, useTrazados } from "@/hooks/use-mapa-data";
import { instanteMadrid } from "@/lib/fechas";
import { posicionesRecientes, seguirParadas, severidadPosicion, tramosRecorrido } from "@/lib/mapa";
import { ClaveTren, Posicion } from "@/types/train";

const SIN_POSICIONES: Posicion[] = [];

const Mapa = () => {
  const [params, setParams] = useSearchParams();
  const [tipo, setTipo] = useState("all");

  const codigo = params.get("tren");
  const fecha = params.get("fecha");
  const seleccion = useMemo(
    () => (codigo && fecha ? { codigo_tren: codigo, fecha } : null),
    [codigo, fecha],
  );
  const seleccionar = ({ codigo_tren, fecha }: ClaveTren) => setParams({ tren: codigo_tren, fecha });

  const consulta = usePosiciones();
  const { data: posiciones = SIN_POSICIONES, dataUpdatedAt } = consulta;
  const detalle = useDetalleTren(seleccion);
  const trazados = useTrazados(seleccion !== null);

  const recientes = useMemo(
    () => posicionesRecientes(posiciones, new Date(dataUpdatedAt)),
    [posiciones, dataUpdatedAt],
  );
  const tipos = useMemo(
    () =>
      [...new Set(recientes.flatMap((p) => p.circulaciones?.rutas?.tipo_servicio ?? []))].sort((a, b) =>
        a.localeCompare(b, "es"),
      ),
    [recientes],
  );
  const visibles = useMemo(
    () => (tipo === "all" ? recientes : recientes.filter((p) => p.circulaciones?.rutas?.tipo_servicio === tipo)),
    [recientes, tipo],
  );

  const paradas = useMemo(
    () =>
      detalle.data
        ? seguirParadas(detalle.data.horarios, detalle.data.observaciones, new Date(detalle.dataUpdatedAt))
        : [],
    [detalle.data, detalle.dataUpdatedAt],
  );
  // Sin trazados (cargando o con error) se dibujan rectas entre paradas.
  const tramos = useMemo(() => tramosRecorrido(paradas, trazados.data ?? {}), [paradas, trazados.data]);

  return (
    <div className="flex min-h-screen flex-col bg-background lg:h-screen">
      <Header />
      <div className="mx-6 h-px bg-border md:mx-10" />
      <main className="grid flex-1 gap-6 px-6 py-5 md:px-10 lg:min-h-0 lg:grid-cols-[1fr_360px]">
        <div className="flex min-h-0 flex-col gap-3">
          <div className="h-[55vh] overflow-hidden rounded border border-border lg:h-auto lg:min-h-0 lg:flex-1">
            <MapaTrenes
              posiciones={visibles}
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
          </ul>
        </div>

        <aside className="lg:min-h-0 lg:overflow-y-auto lg:pr-2">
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
              <div className="flex items-end justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold leading-tight">
                    {visibles.length} {visibles.length === 1 ? "tren" : "trenes"} en circulación
                  </h2>
                  {dataUpdatedAt > 0 && (
                    <p className="mt-1 text-xs text-muted-foreground">
                      Actualizado a las {instanteMadrid(new Date(dataUpdatedAt)).slice(11)}
                    </p>
                  )}
                </div>
                <Select value={tipo} onValueChange={setTipo}>
                  <SelectTrigger className="h-8 w-32 text-xs" aria-label="Tipo de servicio">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Todos</SelectItem>
                    {tipos.map((t) => (
                      <SelectItem key={t} value={t}>
                        {t}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              {consulta.isError && (
                <p role="alert" className="text-sm text-destructive">
                  No se han podido cargar las posiciones. Comprueba la conexión y vuelve a intentarlo.
                </p>
              )}
              {consulta.isLoading ? (
                <Skeleton className="h-64 w-full" />
              ) : visibles.length === 0 && !consulta.isError ? (
                <p className="text-sm text-muted-foreground">
                  Ahora mismo no hay trenes con posición conocida. De madrugada apenas circulan.
                </p>
              ) : (
                <ListaTrenes posiciones={visibles} onSeleccionar={seleccionar} />
              )}
            </div>
          )}
        </aside>
      </main>
    </div>
  );
};

export default Mapa;
