import { useMemo, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { horaMadrid, instanteMadrid } from "@/lib/fechas";
import { minutosRetraso } from "@/lib/mapa";
import { esBusqueda, idTren } from "@/lib/train-utils";
import { cn } from "@/lib/utils";
import { CirculacionComputed, ClaveTren, Filters, Posicion } from "@/types/train";
import { ListaTrenes, TrenListado } from "./ListaTrenes";

const ORDENES = { retraso: "Más retraso", reciente: "Más recientes" };
type Orden = keyof typeof ORDENES;

/**
 * Trenes en circulación, de más a menos retraso. Los que no están en el GTFS no tienen ficha.
 *
 * Los que se han encontrado por otro de sus números salen con ese.
 */
function trenesEnMarcha(posiciones: Posicion[], encontrados: Map<string, CirculacionComputed>): TrenListado[] {
  return posiciones
    .flatMap(({ codigo_tren, fecha, circulaciones: circulacion }) => {
      if (!fecha || !circulacion) return [];
      const { numero, rutas } = encontrados.get(idTren({ codigo_tren, fecha })) ?? {
        numero: codigo_tren,
        rutas: circulacion.rutas,
      };
      return [{ codigo_tren, fecha, numero, rutas, retraso: minutosRetraso(circulacion.delay_segundos) }];
    })
    .sort((a, b) => b.retraso - a.retraso);
}

/** Lo que se dice del retraso de un tren en la lista. */
function textoRetraso({ cancelado, delay_segundos, ha_salido }: CirculacionComputed): TrenListado["retraso"] {
  if (cancelado) return "Cancelado";
  if (delay_segundos !== null) return minutosRetraso(delay_segundos);
  return ha_salido ? "Sin datos" : "Programado";
}

/** Trenes del periodo, con las horas del trayecto buscado. Por retraso, al final van los que no lo tienen. */
function trenesDelPeriodo(circulaciones: CirculacionComputed[], orden: Orden): TrenListado[] {
  const retraso = (c: CirculacionComputed) => c.delay_segundos ?? -Infinity;
  return [...circulaciones]
    .sort((a, b) => (orden === "retraso" && retraso(b) - retraso(a)) || b.salida.localeCompare(a.salida))
    .map((c) => ({
      codigo_tren: c.codigo_tren,
      fecha: c.fecha,
      numero: c.numero,
      rutas: c.rutas,
      detalle: `${c.fecha.slice(8)}/${c.fecha.slice(5, 7)} ${horaMadrid(c.salida)}–${horaMadrid(c.llegada)}`,
      retraso: textoRetraso(c),
    }));
}

/** Qué trayecto miden las horas y los retrasos de la lista, si se han buscado paradas. */
function textoTrayecto({ origen, destino }: Filters): string | null {
  if (!origen && !destino) return null;
  const trayecto = [origen && `desde ${origen.nombre}`, destino && `hasta ${destino.nombre}`];
  return `Horas y retraso ${trayecto.filter(Boolean).join(" ")}`;
}

interface PanelTrenesProps {
  /** Posiciones de ahora mismo, o `null` si el periodo elegido no incluye hoy. */
  enMarcha: { posiciones: Posicion[]; actualizado: number; isLoading: boolean; isError: boolean } | null;
  periodo: { nombre: string; circulaciones: CirculacionComputed[]; isLoading: boolean };
  /** Los mismos trenes del periodo, por `idTren`. */
  encontrados: Map<string, CirculacionComputed>;
  filters: Filters;
  onSeleccionar: (tren: ClaveTren) => void;
}

/** Lista de trenes que acompaña al mapa: los que circulan ahora y los de todo el periodo. */
export function PanelTrenes({ enMarcha, periodo, encontrados, filters, onSeleccionar }: PanelTrenesProps) {
  // Quien busca su tren quiere ver sus últimos viajes; el resto, los que van peor ahora mismo.
  const buscando = esBusqueda(filters);
  const [ordenElegido, setOrden] = useState<Orden | null>(null);
  const [vistaElegida, setVista] = useState<string | null>(null);
  const orden = ordenElegido ?? (buscando ? "reciente" : "retraso");
  const vista = vistaElegida ?? (buscando ? "periodo" : "ahora");
  const ahora = useMemo(
    () => trenesEnMarcha(enMarcha?.posiciones ?? [], encontrados),
    [enMarcha?.posiciones, encontrados],
  );
  const { circulaciones } = periodo;
  const todos = useMemo(() => {
    // Un tren del que no se sabe nada solo interesa a quien lo busca.
    const conocidos = circulaciones.filter((c) => buscando || c.cancelado || c.delay_segundos !== null);
    return trenesDelPeriodo(conocidos, orden);
  }, [circulaciones, buscando, orden]);
  const trayecto = textoTrayecto(filters);
  const total = (trenes: number) => trenes.toLocaleString("es-ES");

  return (
    <Tabs value={enMarcha ? vista : "periodo"} onValueChange={setVista}>
      <TabsList className="sticky top-0 z-10 grid h-9 w-full auto-cols-fr grid-flow-col">
        {enMarcha && (
          <TabsTrigger value="ahora" className="text-xs">
            Ahora · {total(enMarcha.posiciones.length)}
          </TabsTrigger>
        )}
        <TabsTrigger value="periodo" className="text-xs">
          {periodo.nombre} · {total(todos.length)}
        </TabsTrigger>
      </TabsList>

      {enMarcha && (
        <TabsContent value="ahora">
          {enMarcha.isError && (
            <p role="alert" className="py-2 text-sm text-destructive">
              No se han podido cargar las posiciones. Comprueba la conexión y vuelve a intentarlo.
            </p>
          )}
          {enMarcha.isLoading ? (
            <Skeleton className="h-64 w-full" />
          ) : ahora.length > 0 ? (
            <>
              <p className="py-1 text-[11px] text-muted-foreground">
                Trenes en circulación a las {instanteMadrid(new Date(enMarcha.actualizado)).slice(11, 16)}
              </p>
              <ListaTrenes trenes={ahora} onSeleccionar={onSeleccionar} />
            </>
          ) : (
            !enMarcha.isError && (
              <p className="py-2 text-sm text-muted-foreground">
                Ahora mismo no circula ningún tren que cumpla los filtros.
              </p>
            )
          )}
        </TabsContent>
      )}

      <TabsContent value="periodo">
        {periodo.isLoading ? (
          <Skeleton className="h-64 w-full" />
        ) : todos.length > 0 ? (
          <>
            <div role="group" aria-label="Orden de la lista" className="flex gap-3 py-1 text-[11px]">
              {Object.entries(ORDENES).map(([valor, nombre]) => (
                <button
                  key={valor}
                  aria-pressed={orden === valor}
                  onClick={() => setOrden(valor as Orden)}
                  className={cn(orden === valor ? "font-medium" : "text-muted-foreground hover:text-foreground")}
                >
                  {nombre}
                </button>
              ))}
            </div>
            {trayecto && <p className="pb-1 text-[11px] text-muted-foreground">{trayecto}</p>}
            <ListaTrenes key={orden} trenes={todos} onSeleccionar={onSeleccionar} />
          </>
        ) : (
          <p className="py-2 text-sm text-muted-foreground">
            {!buscando
              ? "No hay trenes con datos que cumplan los filtros en este periodo."
              : filters.origen && filters.destino
                ? "Ningún tren directo hace ese trayecto en este periodo."
                : "Ningún tren cumple la búsqueda en este periodo."}
          </p>
        )}
      </TabsContent>
    </Tabs>
  );
}
