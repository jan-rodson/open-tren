import { getDelaySeverity } from "@/lib/train-utils";
import { aspecto } from "./severidad";

/** Minutos de retraso con el color de su severidad. */
export function Retraso({ minutos }: { minutos: number }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap tabular-nums">
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ backgroundColor: aspecto(getDelaySeverity(minutos)).color }}
      />
      {minutos > 0 ? `+${minutos} min` : "En hora"}
    </span>
  );
}
