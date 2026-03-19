import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { CirculacionComputed } from "@/types/train";

interface KpiCardsProps {
  data: CirculacionComputed[];
  isLoading: boolean;
}

function KpiCard({ label, value, subtitle, isLoading }: { label: string; value: string; subtitle?: string; isLoading: boolean }) {
  return (
    <Card className="bg-card border-border">
      <CardContent className="p-5">
        <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">{label}</p>
        {isLoading ? (
          <Skeleton className="mt-3 h-10 w-20" />
        ) : (
          <>
            <p className="mt-3 text-3xl font-extrabold tracking-tight text-foreground leading-none">{value}</p>
            {subtitle && (
              <p className="mt-1.5 text-xs text-muted-foreground">{subtitle}</p>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}

export function KpiCards({ data, isLoading }: KpiCardsProps) {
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
    <div className="grid grid-cols-2 gap-3 px-6 py-4 md:grid-cols-5 md:px-10">
      <KpiCard label="Total trenes" value={total.toLocaleString("es-ES")} isLoading={isLoading} />
      <KpiCard label="Con retraso" value={conRetraso.toLocaleString("es-ES")} subtitle={`de ${total.toLocaleString("es-ES")} trenes`} isLoading={isLoading} />
      <KpiCard label="% Con retraso" value={`${pctRetraso}%`} isLoading={isLoading} />
      <KpiCard label="Retraso medio" value={`${retrasoMedio}`} subtitle="minutos" isLoading={isLoading} />
      <KpiCard label="% Trayecto" value={`${retrasoPctMedio}%`} subtitle="retraso medio" isLoading={isLoading} />
    </div>
  );
}
