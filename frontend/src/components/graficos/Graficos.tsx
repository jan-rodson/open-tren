import { TrenMedido } from "@/tipos";
import { Distribucion } from "./Distribucion";
import { Evolucion } from "./Evolucion";
import { FiabilidadRutas } from "./FiabilidadRutas";
import { RetrasoPorTipo } from "./RetrasoPorTipo";

const GRAFICOS = [FiabilidadRutas, RetrasoPorTipo, Distribucion, Evolucion];

/** Los cuatro gráficos de los trenes medidos. */
export default function Graficos({ trenes }: { trenes: TrenMedido[] }) {
  if (trenes.length === 0) {
    return (
      <p className="px-6 py-5 text-sm text-muted-foreground md:px-10">
        Con estos filtros no ha llegado ningún tren con datos: no hay nada que dibujar.
      </p>
    );
  }
  return (
    <div className="mx-6 grid gap-px bg-border md:mx-10 md:grid-cols-2">
      {GRAFICOS.map((Grafico, i) => (
        <div key={i} className="min-w-0 bg-background p-5">
          <Grafico trenes={trenes} />
        </div>
      ))}
    </div>
  );
}
