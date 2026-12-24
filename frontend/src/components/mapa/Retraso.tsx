import { franja, textoRetraso } from "@/lib/trenes";
import { aspecto } from "./aspecto";

/** Minutos de retraso con el color de su franja; con `≈` si son una estimación. */
export function Retraso({ minutos, estimado = false }: { minutos: number; estimado?: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap tabular-nums">
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: aspecto(franja(minutos)).color }} />
      {estimado && "≈ "}
      {textoRetraso(minutos)}
    </span>
  );
}
