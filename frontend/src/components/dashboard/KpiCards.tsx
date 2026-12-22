import { CirculacionComputed } from "@/types/train";
import { Skeleton } from "@/components/ui/skeleton";

interface KpiCardsProps {
  /** Trenes con datos que ya han salido, sin los cancelados. */
  data: CirculacionComputed[];
  cancelados: number;
  isLoading: boolean;
}

function KpiCard({ label, value, isLoading }: { label: string; value: string; isLoading: boolean }) {
  return (
    <div className="space-y-1">
      {isLoading ? (
        <Skeleton className="h-8 w-20" />
      ) : (
        <p
          className="text-2xl font-semibold tracking-[-0.02em] text-foreground"
          style={{ fontFamily: "'Space Grotesk', sans-serif" }}
        >
          {value}
        </p>
      )}
      <p className="text-[10px] uppercase tracking-[0.12em] text-muted-foreground">{label}</p>
    </div>
  );
}

export function KpiCards({ data, cancelados, isLoading }: KpiCardsProps) {
  const total = data.length;
  const conRetraso = data.filter((d) => (d.delay_segundos ?? 0) > 120).length;
  const pctRetraso = total > 0 ? ((conRetraso / total) * 100).toFixed(1) : "0";
  const retrasoMedio = total > 0
    ? (data.reduce((s, d) => s + d.delay_minutos, 0) / total).toFixed(1)
    : "0";
  const retrasoPctMedio = total > 0
    ? (data.reduce((s, d) => s + d.delay_pct_trayecto, 0) / total).toFixed(1)
    : "0";

  return (
    <div className="grid grid-cols-2 gap-4 px-6 py-6 md:px-10 md:grid-cols-6">
      <KpiCard label="Trenes con datos" value={total.toLocaleString("es-ES")} isLoading={isLoading} />
      <KpiCard label="Con retraso" value={conRetraso.toLocaleString("es-ES")} isLoading={isLoading} />
      <KpiCard label="% con retraso" value={`${pctRetraso}%`} isLoading={isLoading} />
      <KpiCard label="Retraso medio" value={`${retrasoMedio} min`} isLoading={isLoading} />
      <KpiCard label="% del trayecto" value={`${retrasoPctMedio}%`} isLoading={isLoading} />
      <KpiCard label="Cancelados" value={cancelados.toLocaleString("es-ES")} isLoading={isLoading} />
    </div>
  );
}
