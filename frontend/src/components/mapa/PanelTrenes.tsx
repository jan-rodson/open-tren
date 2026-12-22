import { useMemo, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { instanteMadrid } from "@/lib/fechas";
import { minutosRetraso } from "@/lib/mapa";
import { cn } from "@/lib/utils";
import { CirculacionComputed, ClaveTren, Posicion } from "@/types/train";
import { ListaTrenes, TrenListado } from "./ListaTrenes";

const ORDENES = { retraso: "Más retraso", reciente: "Más recientes" };
type Orden = keyof typeof ORDENES;

/** Trenes en circulación, de más a menos retraso. Los que no están en el GTFS no tienen ficha. */
function trenesEnMarcha(posiciones: Posicion[]): TrenListado[] {
  return posiciones
    .flatMap(({ codigo_tren, fecha, circulaciones: circulacion }) =>
      fecha && circulacion
        ? [{ codigo_tren, fecha, rutas: circulacion.rutas, retraso: minutosRetraso(circulacion.delay_segundos) }]
        : [],
    )
    .sort((a, b) => b.retraso - a.retraso);
}

/** Trenes del periodo. Por retraso, los cancelados van al final. */
function trenesDelPeriodo(circulaciones: CirculacionComputed[], orden: Orden): TrenListado[] {
  const salida = (c: CirculacionComputed) => `${c.fecha} ${c.hora_salida}`;
  const retraso = (c: CirculacionComputed) => (c.cancelado ? -Infinity : c.delay_minutos);
  return [...circulaciones]
    .sort((a, b) => (orden === "retraso" && retraso(b) - retraso(a)) || salida(b).localeCompare(salida(a)))
    .flatMap((c) =>
      c.codigo_tren && c.fecha
        ? [
            {
              codigo_tren: c.codigo_tren,
              fecha: c.fecha,
              rutas: c.rutas,
              detalle: `${c.fecha.slice(8)}/${c.fecha.slice(5, 7)} ${c.hora_salida?.slice(0, 5)}`,
              retraso: c.cancelado ? null : minutosRetraso(c.delay_segundos),
            },
          ]
        : [],
    );
}

interface PanelTrenesProps {
  /** Posiciones de ahora mismo, o `null` si el periodo elegido no incluye hoy. */
  enMarcha: { posiciones: Posicion[]; actualizado: number; isLoading: boolean; isError: boolean } | null;
  periodo: { nombre: string; circulaciones: CirculacionComputed[]; isLoading: boolean };
  onSeleccionar: (tren: ClaveTren) => void;
}

/** Lista de trenes que acompaña al mapa: los que circulan ahora y los de todo el periodo. */
export function PanelTrenes({ enMarcha, periodo, onSeleccionar }: PanelTrenesProps) {
  const [orden, setOrden] = useState<Orden>("retraso");
  const [vista, setVista] = useState("ahora");
  const ahora = useMemo(() => trenesEnMarcha(enMarcha?.posiciones ?? []), [enMarcha?.posiciones]);
  const todos = useMemo(() => trenesDelPeriodo(periodo.circulaciones, orden), [periodo.circulaciones, orden]);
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
            <ListaTrenes key={orden} trenes={todos} onSeleccionar={onSeleccionar} />
          </>
        ) : (
          <p className="py-2 text-sm text-muted-foreground">
            No hay trenes con datos que cumplan los filtros en este periodo.
          </p>
        )}
      </TabsContent>
    </Tabs>
  );
}
