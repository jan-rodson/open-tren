import { clsx } from "clsx";
import { ArrowLeft } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { DetalleTren } from "@/hooks/use-mapa";
import { fechaCorta, horaMadrid } from "@/lib/fechas";
import { ParadaSeguida } from "@/lib/mapa";
import { numeroComercial, textoRuta } from "@/lib/trenes";
import { Circulacion, ClaveTren, Viaje } from "@/tipos";
import { GraficoRetraso } from "./GraficoRetraso";
import { Retraso } from "./Retraso";

interface PanelTrenProps {
  tren: ClaveTren;
  detalle: DetalleTren | undefined;
  paradas: ParadaSeguida[];
  /** El trayecto que se ha buscado, si es de este tren. */
  viaje?: Viaje;
  hayError: boolean;
  onVolver: () => void;
}

/** «AVANT 34262 (Figueres → Barcelona)», una vez cada número que no es el del tren. */
function textoOtrosNumeros(codigo: string, otros: Circulacion[]): string {
  const textos = new Map(
    otros.map(({ codigo_tren, ruta }) => {
      const numero = numeroComercial(codigo_tren);
      return [numero, ruta ? `${ruta.tipo_servicio} ${numero} (${textoRuta(ruta)})` : numero];
    }),
  );
  textos.delete(numeroComercial(codigo));
  return [...textos.values()].join(", ");
}

/** Ficha del tren elegido: gráfica del retraso y lista de paradas. */
export function PanelTren({ tren, detalle, paradas, viaje, hayError, onVolver }: PanelTrenProps) {
  const circulacion = detalle?.circulacion;
  const cancelado = circulacion?.cancelado ?? false;
  const otrosNumeros = textoOtrosNumeros(tren.codigo_tren, detalle?.otrosNumeros ?? []);
  const sube = paradas.findIndex((p) => p.parada.parada_id === viaje?.subida);
  const baja = paradas.findIndex((p) => p.parada.parada_id === viaje?.bajada);
  /** Si el trayecto buscado es solo una parte del recorrido. Se destaca, y lo demás queda en gris. */
  const esParte = baja !== -1 && (sube > 0 || baja < paradas.length - 1);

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
          {circulacion?.ruta ? textoRuta(circulacion.ruta) : `Tren ${numeroComercial(tren.codigo_tren)}`}
        </h2>
        <p className="mt-1 text-xs text-muted-foreground">
          {[circulacion?.ruta?.tipo_servicio, numeroComercial(tren.codigo_tren), fechaCorta(tren.fecha)]
            .filter(Boolean)
            .join(" · ")}
        </p>
        {otrosNumeros && (
          <p className="mt-1 text-xs text-muted-foreground">También se vende como {otrosNumeros}</p>
        )}
        {cancelado && <p className="mt-2 text-sm font-medium text-destructive">Cancelado</p>}
      </div>

      {hayError ? (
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
                className={clsx(
                  "flex items-baseline gap-3 border-b border-border py-1.5 text-xs last:border-0",
                  estado === "proxima" && !cancelado && "font-semibold",
                  esParte && (i < sube || i > baja) && "text-muted-foreground",
                )}
              >
                <span className="w-10 shrink-0 tabular-nums text-muted-foreground">
                  {horaMadrid(orden === paradas[0].orden ? salida : llegada)}
                </span>
                <span className={clsx("flex-1", estado === "pasada" && !esParte && "text-muted-foreground")}>
                  {parada.nombre}
                  {estado === "proxima" && !cancelado && (
                    <span className="ml-2 font-normal text-muted-foreground">próxima</span>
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
