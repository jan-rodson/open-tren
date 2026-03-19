import { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

const BIN_SIZE = 5; // 5% increments

export function RouteScatterChart({ data }: Props) {
  const chartData = useMemo(() => {
    // Compute delay_pct per route (aggregated)
    const routeMap = new Map<string, { total: number; delayed: number; totalPct: number }>();

    data.forEach((c) => {
      const key = c.route_id ?? "unknown";
      const existing = routeMap.get(key) || { total: 0, delayed: 0, totalPct: 0 };
      existing.total++;
      if (c.delay_minutos > 2) {
        existing.delayed++;
        existing.totalPct += c.delay_pct_trayecto;
      }
      routeMap.set(key, existing);
    });

    // Calculate % of delayed trips per route
    const pctValues = Array.from(routeMap.values()).map((r) => {
      return r.total > 0 ? (r.delayed / r.total) * 100 : 0;
    });

    // Find max and create bins
    const maxPct = Math.max(...pctValues, 0);
    const maxBin = Math.ceil(maxPct / BIN_SIZE) * BIN_SIZE;
    const bins: { range: string; count: number }[] = [];

    for (let i = 0; i <= maxBin; i += BIN_SIZE) {
      const upper = i + BIN_SIZE;
      bins.push({
        range: `${i}–${upper}%`,
        count: pctValues.filter((v) => v >= i && v < upper).length,
      });
    }

    // Ensure at least one 0% bin if empty
    if (bins.length === 0) {
      bins.push({ range: "0–5%", count: 0 });
    }

    return bins;
  }, [data]);

  return (
    <div>
      <p className="mb-4 text-xs font-medium text-muted-foreground">Distribución de fiabilidad por ruta (% viajes con retraso)</p>
      <ResponsiveContainer width="100%" height={240}>
        <BarChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14%)" vertical={false} />
          <XAxis dataKey="range" stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <YAxis stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} label={{ value: "Rutas", angle: -90, position: "insideLeft", style: { fontSize: 10, fill: "hsl(0 0% 35%)" } }} />
          <Tooltip
            contentStyle={{ backgroundColor: "hsl(0 0% 8%)", border: "1px solid hsl(0 0% 14%)", borderRadius: 4, fontSize: 11 }}
            formatter={(value: number) => [`${value} rutas`, "Cantidad"]}
          />
          <Bar dataKey="count" name="Rutas" fill="hsl(207 70% 55%)" radius={[2, 2, 0, 0]} barSize={24} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
