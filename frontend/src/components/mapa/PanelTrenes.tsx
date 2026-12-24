import { useMemo, useState } from "react";
import { clsx } from "clsx";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { fechaCorta, horaMadrid } from "@/lib/fechas";
import { enMinutos, retrasoPosicion } from "@/lib/mapa";
import { esBusqueda, idTren } from "@/lib/trenes";
import { ClaveTren, Filtros, Posicion, Tren } from "@/tipos";
import { ListaTrenes, TrenListado } from "./ListaTrenes";

const ORDENES = { retraso: "Más retraso", reciente: "Más recientes" };
type Orden = keyof typeof ORDENES;

/**
 * Trenes en circulación, de más a menos retraso. Los que no están en el GTFS no tienen ficha.
 *
 * Los que se han encontrado por otro de sus números salen con ese.
 */
function trenesEnMarcha(posiciones: Posicion[], encontrados: Map<string, Tren>): TrenListado[] {
  const retraso = (p: Posicion) => retrasoPosicion(p) ?? -Infinity;
  return [...posiciones]
    .sort((a, b) => retraso(b) - retraso(a))
    .flatMap((posicion) => {
      const { codigo_tren, fecha, circulacion } = posicion;
      if (!fecha || !circulacion) return [];
      const { numero, ruta } = encontrados.get(idTren(posicion)) ?? { numero: codigo_tren, ruta: circulacion.ruta };
      return [{ codigo_tren, fecha, numero, ruta, retraso: retrasoPosicion(posicion) ?? "Sin datos" }];
    });
}

/** Lo que se dice del retraso de un tren en la lista. */
function situacion({ cancelado, delay_segundos, ha_salido }: Tren): TrenListado["retraso"] {
  if (cancelado) return "Cancelado";
  if (delay_segundos !== null) return enMinutos(delay_segundos);
  return ha_salido ? "Sin datos" : "Programado";
}

/** Trenes del periodo, con las horas del trayecto buscado. Por retraso, al final van los que no lo tienen. */
function trenesDelPeriodo(trenes: Tren[], orden: Orden): TrenListado[] {
  const retraso = (t: Tren) => t.delay_segundos ?? -Infinity;
  return [...trenes]
    .sort((a, b) => (orden === "retraso" && retraso(b) - retraso(a)) || b.salida.localeCompare(a.salida))
    .map((t) => ({
      codigo_tren: t.codigo_tren,
      fecha: t.fecha,
      numero: t.numero,
      ruta: t.ruta,
      detalle: `${fechaCorta(t.fecha).slice(0, 5)} ${horaMadrid(t.salida)}–${horaMadrid(t.llegada)}`,
      retraso: situacion(t),
    }));
}

/** Qué trayecto miden las horas y los retrasos de la lista, si se han buscado paradas. */
function textoTrayecto({ origen, destino }: Filtros): string | null {
  if (!origen && !destino) return null;
  const trayecto = [origen && `desde ${origen.nombre}`, destino && `hasta ${destino.nombre}`];
  return `Horas y retraso ${trayecto.filter(Boolean).join(" ")}`;
}

interface PanelTrenesProps {
  /** Posiciones de ahora mismo, o `null` si el periodo elegido no incluye hoy. */
  enMarcha: { posiciones: Posicion[]; actualizado: Date; cargando: boolean; hayError: boolean } | null;
  periodo: { nombre: string; trenes: Tren[]; cargando: boolean };
  /** Los mismos trenes del periodo, por `idTren`. */
  encontrados: Map<string, Tren>;
  filtros: Filtros;
  onSeleccionar: (tren: ClaveTren) => void;
}

/** Lista de trenes que acompaña al mapa: los que circulan ahora y los de todo el periodo. */
export function PanelTrenes({ enMarcha, periodo, encontrados, filtros, onSeleccionar }: PanelTrenesProps) {
  // Quien busca su tren quiere ver sus últimos viajes; el resto, los que van peor ahora mismo.
  const buscando = esBusqueda(filtros);
  const [ordenElegido, setOrden] = useState<Orden | null>(null);
  const [vistaElegida, setVista] = useState<string | null>(null);
  const orden = ordenElegido ?? (buscando ? "reciente" : "retraso");
  const vista = vistaElegida ?? (buscando ? "periodo" : "ahora");
  const ahora = useMemo(
    () => trenesEnMarcha(enMarcha?.posiciones ?? [], encontrados),
    [enMarcha?.posiciones, encontrados],
  );
  const { trenes } = periodo;
  const todos = useMemo(() => {
    // Un tren del que no se sabe nada solo interesa a quien lo busca.
    const conocidos = trenes.filter((t) => buscando || t.cancelado || t.delay_segundos !== null);
    return trenesDelPeriodo(conocidos, orden);
  }, [trenes, buscando, orden]);
  const trayecto = textoTrayecto(filtros);
  const total = (cuantos: number) => cuantos.toLocaleString("es-ES");

  return (
    <Tabs value={enMarcha ? vista : "periodo"} onValueChange={setVista}>
      <TabsList>
        {enMarcha && <TabsTrigger value="ahora">Ahora · {total(enMarcha.posiciones.length)}</TabsTrigger>}
        <TabsTrigger value="periodo">
          {periodo.nombre} · {total(todos.length)}
        </TabsTrigger>
      </TabsList>

      {enMarcha && (
        <TabsContent value="ahora">
          {enMarcha.hayError && (
            <p role="alert" className="py-2 text-sm text-destructive">
              No se han podido cargar las posiciones. Comprueba la conexión y vuelve a intentarlo.
            </p>
          )}
          {enMarcha.cargando ? (
            <Skeleton className="h-64 w-full" />
          ) : ahora.length > 0 ? (
            <>
              <p className="py-1 text-[11px] text-muted-foreground">
                Trenes en circulación a las {horaMadrid(enMarcha.actualizado)}
              </p>
              <ListaTrenes trenes={ahora} onSeleccionar={onSeleccionar} />
            </>
          ) : (
            !enMarcha.hayError && (
              <p className="py-2 text-sm text-muted-foreground">
                Ahora mismo no circula ningún tren que cumpla los filtros.
              </p>
            )
          )}
        </TabsContent>
      )}

      <TabsContent value="periodo">
        {periodo.cargando ? (
          <Skeleton className="h-64 w-full" />
        ) : todos.length > 0 ? (
          <>
            <div role="group" aria-label="Orden de la lista" className="flex gap-3 py-1 text-[11px]">
              {Object.entries(ORDENES).map(([valor, nombre]) => (
                <button
                  key={valor}
                  aria-pressed={orden === valor}
                  onClick={() => setOrden(valor as Orden)}
                  className={clsx(orden === valor ? "font-medium" : "text-muted-foreground hover:text-foreground")}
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
              : filtros.origen && filtros.destino
                ? "Ningún tren directo hace ese trayecto en este periodo."
                : "Ningún tren cumple la búsqueda en este periodo."}
          </p>
        )}
      </TabsContent>
    </Tabs>
  );
}
