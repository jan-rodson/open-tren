import { useState } from "react";
import { Button } from "@/components/ui/button";
import { ClaveTren, Ruta } from "@/types/train";
import { Retraso } from "./Retraso";

/** Trenes que se añaden cada vez: en un mes hay decenas de miles. */
const POR_PAGINA = 50;

export interface TrenListado extends ClaveTren {
  rutas: Ruta | null;
  /** Lo que se añade tras el tipo y el número, como el día y la hora de salida. */
  detalle?: string;
  /** Minutos de retraso, o `null` si está cancelado. */
  retraso: number | null;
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
        {trenes.slice(0, mostrados).map(({ codigo_tren, fecha, rutas, detalle, retraso }) => (
          <li key={`${codigo_tren}-${fecha}`} className="border-b border-border last:border-0">
            <button
              onClick={() => onSeleccionar({ codigo_tren, fecha })}
              className="flex w-full items-center justify-between gap-3 py-2 text-left text-xs hover:bg-muted/50"
            >
              <span className="min-w-0">
                <span className="block truncate">
                  {rutas?.origen_nombre} → {rutas?.destino_nombre}
                </span>
                <span className="block truncate text-muted-foreground">
                  {[rutas?.tipo_servicio, codigo_tren, detalle].filter(Boolean).join(" · ")}
                </span>
              </span>
              {retraso === null ? (
                <span className="text-destructive">Cancelado</span>
              ) : (
                <Retraso minutos={retraso} />
              )}
            </button>
          </li>
        ))}
      </ul>
      {trenes.length > mostrados && (
        <Button
          variant="ghost"
          size="sm"
          className="mt-2 w-full text-xs"
          onClick={() => setMostrados(mostrados + POR_PAGINA)}
        >
          Mostrar más
        </Button>
      )}
    </>
  );
}
