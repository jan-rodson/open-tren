import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { CirculacionComputed } from "@/types/train";

interface KpiCardsProps {
  data: CirculacionComputed[];
  isLoading: boolean;
}

function KpiCard({ label, value, isLoading }: { label: string; value: string; isLoading: boolean }) {
  return (
    <Card className="bg-card border-border">
      <CardContent className="p-5 md:p-6">
        <p className="text-xs uppercase tracking-[0.15em] text-muted-foreground mb-3">{label}</p>
        {isLoading ? (
          <Skeleton className="h-9 w-24" />
        ) : (
          <p className="text-3xl font-bold text-foreground" style={{ fontFamily: 'var(--font-display)' }}>
            {value}
          </p>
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
    <div className="grid grid-cols-2 gap-4 px-8 py-6 md:grid-cols-5 md:px-12">
      <KpiCard label="Total trenes" value={String(total)} isLoading={isLoading} />
      <KpiCard label="Con retraso" value={String(conRetraso)} isLoading={isLoading} />
      <KpiCard label="% con retraso" value={`${pctRetraso}%`} isLoading={isLoading} />
      <KpiCard label="Retraso medio" value={`${retrasoMedio} min`} isLoading={isLoading} />
      <KpiCard label="% trayecto" value={`${retrasoPctMedio}%`} isLoading={isLoading} />
    </div>
  );
}
