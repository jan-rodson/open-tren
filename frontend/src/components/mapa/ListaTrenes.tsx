import { useState } from "react";
import { clsx } from "clsx";
import { BOTON } from "@/components/ui/clases";
import { idTren, numeroComercial, textoRuta } from "@/lib/trenes";
import { ClaveTren, Ruta } from "@/tipos";
import { Retraso } from "./Retraso";

/** Trenes que se añaden cada vez: en un mes hay decenas de miles. */
const POR_PAGINA = 50;

export interface TrenListado extends ClaveTren {
  /** Código por el que se ha encontrado, que puede no ser el del tren. */
  numero: string;
  ruta: Ruta | null;
  /** Lo que se añade tras el tipo y el número, como el día y las horas. */
  detalle?: string;
  /** Minutos de retraso, o por qué no los hay. */
  retraso: number | "Cancelado" | "Programado" | "Sin datos";
}

interface ListaTrenesProps {
  trenes: TrenListado[];
  onSeleccionar: (tren: ClaveTren) => void;
}

/** Lista de trenes para elegir uno. Es también la alternativa al mapa con teclado. */
export function ListaTrenes({ trenes, onSeleccionar }: ListaTrenesProps) {
  const [mostrados, setMostrados] = useState(POR_PAGINA);

  return (
    <>
      <ul>
        {trenes.slice(0, mostrados).map(({ codigo_tren, fecha, numero, ruta, detalle, retraso }) => (
          <li key={idTren({ codigo_tren, fecha })} className="border-b border-border last:border-0">
            <button
              onClick={() => onSeleccionar({ codigo_tren, fecha })}
              className="flex w-full items-center justify-between gap-3 py-2 text-left text-xs hover:bg-muted/50"
            >
              <span className="min-w-0">
                <span className="block">{ruta && textoRuta(ruta)}</span>
                <span className="block truncate text-muted-foreground">
                  {[ruta?.tipo_servicio, numeroComercial(numero), detalle].filter(Boolean).join(" · ")}
                </span>
              </span>
              {typeof retraso === "number" ? (
                <Retraso minutos={retraso} />
              ) : (
                <span className={clsx("shrink-0", retraso === "Cancelado" ? "text-destructive" : "text-muted-foreground")}>
                  {retraso}
                </span>
              )}
            </button>
          </li>
        ))}
      </ul>
      {trenes.length > mostrados && (
        <button
          onClick={() => setMostrados(mostrados + POR_PAGINA)}
          className={clsx(BOTON, "mt-2 h-9 w-full text-xs font-medium")}
        >
          Mostrar más
        </button>
      )}
    </>
  );
}
