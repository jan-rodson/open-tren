import { ArrowLeft } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { DetalleTren } from "@/hooks/use-mapa-data";
import { horaMadrid } from "@/lib/fechas";
import { ParadaSeguida } from "@/lib/mapa";
import { numeroComercial } from "@/lib/train-utils";
import { cn } from "@/lib/utils";
import { Circulacion, ClaveTren, Viaje } from "@/types/train";
import { GraficoRetraso } from "./GraficoRetraso";
import { Retraso } from "./Retraso";

interface PanelTrenProps {
  tren: ClaveTren;
  detalle: DetalleTren | undefined;
  paradas: ParadaSeguida[];
  /** El trayecto que se ha buscado, si es de este tren. */
  viaje?: Viaje;
  isError: boolean;
  onVolver: () => void;
}

/** «AVANT 34262 (Figueres → Barcelona)», una vez cada número que no es el del tren. */
function textoOtrosNumeros(codigo: string, otros: Circulacion[]): string {
  const textos = new Map(
    otros.map(({ codigo_tren, rutas }) => {
      const numero = numeroComercial(codigo_tren);
      const trayecto = rutas ? ` (${rutas.origen_nombre} → ${rutas.destino_nombre})` : "";
      return [numero, [rutas?.tipo_servicio, numero].filter(Boolean).join(" ") + trayecto];
    }),
  );
  textos.delete(numeroComercial(codigo));
  return [...textos.values()].join(", ");
}

/** Ficha del tren elegido: gráfica del retraso y lista de paradas. */
export function PanelTren({ tren, detalle, paradas, viaje, isError, onVolver }: PanelTrenProps) {
  const circulacion = detalle?.circulacion;
  const cancelado = circulacion?.cancelado ?? false;
  const otrosNumeros = textoOtrosNumeros(tren.codigo_tren, detalle?.otrosNumeros ?? []);
  const sube = paradas.findIndex((p) => p.parada.parada_id === viaje?.subida);
  const baja = paradas.findIndex((p) => p.parada.parada_id === viaje?.bajada);

  return (
    <div className="space-y-5">
      <div>
        <button
          onClick={onVolver}
          className="mb-3 inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Todos los trenes
        </button>
        <h2 className="text-lg font-semibold leading-tight">
          {circulacion?.rutas
            ? `${circulacion.rutas.origen_nombre} → ${circulacion.rutas.destino_nombre}`
            : `Tren ${numeroComercial(tren.codigo_tren)}`}
        </h2>
        <p className="mt-1 text-xs text-muted-foreground">
          {[circulacion?.rutas?.tipo_servicio, numeroComercial(tren.codigo_tren), tren.fecha.split("-").reverse().join("-")]
            .filter(Boolean)
            .join(" · ")}
        </p>
        {otrosNumeros && (
          <p className="mt-1 text-xs text-muted-foreground">También se vende como {otrosNumeros}</p>
        )}
        {cancelado && <p className="mt-2 text-sm font-medium text-destructive">Cancelado</p>}
      </div>

      {isError ? (
        <p role="alert" className="text-sm text-destructive">
          No se han podido cargar los datos de este tren.
        </p>
      ) : !detalle ? (
        <Skeleton className="h-64 w-full" />
      ) : !circulacion ? (
        <p className="text-sm text-muted-foreground">No hay ningún tren con ese código en esa fecha.</p>
      ) : paradas.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          No hay paradas guardadas de este viaje: es anterior a que se empezaran a registrar.
        </p>
      ) : (
        <>
          {!cancelado &&
            (paradas.some((p) => p.retraso !== null) ? (
              <GraficoRetraso paradas={paradas} />
            ) : (
              <p className="text-sm text-muted-foreground">Aún no hay retrasos registrados en este viaje.</p>
            ))}
          <ol>
            {paradas.map(({ orden, parada, llegada, salida, estado, retraso, estimado }, i) => (
              <li
                key={orden}
                className={cn(
                  "flex items-baseline gap-3 border-b border-border py-1.5 text-xs last:border-0",
                  estado === "proxima" && !cancelado && "font-semibold",
                  // Lo que queda fuera del trayecto buscado.
                  baja !== -1 && (i < sube || i > baja) && "opacity-40",
                )}
              >
                <span className="w-10 shrink-0 tabular-nums text-muted-foreground">
                  {horaMadrid(orden === paradas[0].orden ? salida : llegada)}
                </span>
                <span className={cn("flex-1", estado === "pasada" && "text-muted-foreground")}>
                  {parada.nombre}
                  {estado === "proxima" && !cancelado && (
                    <span className="ml-2 text-[10px] font-normal text-muted-foreground">próxima</span>
                  )}
                </span>
                {cancelado ? null : retraso !== null ? (
                  <Retraso minutos={retraso} estimado={estimado} />
                ) : (
                  estado === "pasada" && <span className="text-muted-foreground">sin dato</span>
                )}
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}
