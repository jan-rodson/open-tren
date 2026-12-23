import { severidad, textoRetraso } from "@/lib/trenes";
import { aspecto } from "./severidad";

/** Minutos de retraso con el color de su severidad; con `≈` si son una estimación. */
export function Retraso({ minutos, estimado = false }: { minutos: number; estimado?: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap tabular-nums">
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: aspecto(severidad(minutos)).color }} />
      {estimado && "≈ "}
      {textoRetraso(minutos)}
    </span>
  );
}
