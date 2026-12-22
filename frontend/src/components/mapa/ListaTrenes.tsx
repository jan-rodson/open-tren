import { minutosRetraso } from "@/lib/mapa";
import { ClaveTren, Posicion } from "@/types/train";
import { Retraso } from "./Retraso";

interface ListaTrenesProps {
  posiciones: Posicion[];
  onSeleccionar: (tren: ClaveTren) => void;
}

/** Trenes en circulación, de más a menos retraso. Es la alternativa al mapa con teclado. */
export function ListaTrenes({ posiciones, onSeleccionar }: ListaTrenesProps) {
  const trenes = posiciones
    .flatMap(({ vehiculo_id, codigo_tren, fecha, circulaciones: circulacion }) =>
      fecha && circulacion
        ? [{ vehiculo_id, codigo_tren, fecha, rutas: circulacion.rutas, retraso: minutosRetraso(circulacion.delay_segundos) }]
        : [],
    )
    .sort((a, b) => b.retraso - a.retraso);

  return (
    <ul>
      {trenes.map(({ vehiculo_id, codigo_tren, fecha, rutas, retraso }) => (
        <li key={vehiculo_id} className="border-b border-border last:border-0">
          <button
            onClick={() => onSeleccionar({ codigo_tren, fecha })}
            className="flex w-full items-center justify-between gap-3 py-2 text-left text-xs hover:bg-muted/50"
          >
            <span className="min-w-0">
              <span className="block truncate">
                {rutas?.origen_nombre} → {rutas?.destino_nombre}
              </span>
              <span className="text-muted-foreground">
                {rutas?.tipo_servicio} · {codigo_tren}
              </span>
            </span>
            <Retraso minutos={retraso} />
          </button>
        </li>
      ))}
    </ul>
  );
}
