import { Skeleton } from "@/components/ui/skeleton";
import { decimal, media, porcentajeTrayecto, retrasoMedio, vaTarde } from "@/lib/trenes";
import { TrenMedido } from "@/tipos";

interface IndicadoresProps {
  /** Trenes con datos que ya han salido, sin los cancelados. */
  trenes: TrenMedido[];
  cancelados: number;
  cargando: boolean;
}

/** Cifras del periodo. Sin trenes que medir, los porcentajes y las medias no se saben: no son 0. */
export function Indicadores({ trenes, cancelados, cargando }: IndicadoresProps) {
  const total = trenes.length;
  const tarde = trenes.filter(vaTarde).length;
  const entero = (valor: number) => valor.toLocaleString("es-ES");
  const cifras = {
    "Trenes con datos": entero(total),
    "Con retraso": entero(tarde),
    "% con retraso": total ? `${decimal((tarde / total) * 100)}%` : "—",
    "Retraso medio": total ? `${decimal(retrasoMedio(trenes))} min` : "—",
    "% del trayecto": total ? `${decimal(media(trenes.map(porcentajeTrayecto)))}%` : "—",
    Cancelados: entero(cancelados),
  };

  return (
    <dl className="grid grid-cols-2 gap-4 px-6 py-6 md:grid-cols-6 md:px-10">
      {Object.entries(cifras).map(([nombre, cifra]) => (
        <div key={nombre} className="flex flex-col-reverse justify-end gap-1">
          <dt className="text-[10px] uppercase tracking-[0.12em] text-muted-foreground">{nombre}</dt>
          <dd className="font-titulo text-2xl font-semibold tracking-[-0.02em]">
            {cargando ? <Skeleton className="h-8 w-20" /> : cifra}
          </dd>
        </div>
      ))}
    </dl>
  );
}
