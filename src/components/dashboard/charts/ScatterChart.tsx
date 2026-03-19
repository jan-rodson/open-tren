import { useMemo } from "react";
import { ScatterChart as RechartsScatter, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ZAxis } from "recharts";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

export function RouteScatterChart({ data }: Props) {
  const points = useMemo(() => {
    const routeMap = new Map<string, { origen: string; destino: string; tipo: string; total: number; delayed: number; totalPct: number }>();
    
    data.forEach((c) => {
      const key = `${c.rutas?.origen_nombre}-${c.rutas?.destino_nombre}`;
      const existing = routeMap.get(key) || {
        origen: c.rutas?.origen_nombre ?? "",
        destino: c.rutas?.destino_nombre ?? "",
        tipo: c.rutas?.tipo_servicio ?? "",
        total: 0,
        delayed: 0,
        totalPct: 0,
      };
      existing.total++;
      if (c.delay_minutos > 2) existing.delayed++;
      existing.totalPct += c.delay_pct_trayecto;
      routeMap.set(key, existing);
    });

    return Array.from(routeMap.values()).map((r) => ({
      x: r.delayed,
      y: r.total > 0 ? Math.round((r.totalPct / r.total) * 10) / 10 : 0,
      origen: r.origen,
      destino: r.destino,
      tipo: r.tipo,
      totalViajes: r.total,
    }));
  }, [data]);

  return (
    <div>
      <p className="mb-4 text-xs font-medium text-muted-foreground">Fiabilidad por ruta</p>
      <ResponsiveContainer width="100%" height={240}>
        <RechartsScatter data={points}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14%)" />
          <XAxis dataKey="x" name="Con retraso" stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <YAxis dataKey="y" name="Retraso %" stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <ZAxis range={[30, 300]} />
          <Tooltip
            content={({ payload }) => {
              if (!payload?.length) return null;
              const d = payload[0].payload;
              return (
                <div className="rounded border border-border bg-popover px-3 py-2 text-xs shadow-lg">
                  <p className="font-medium text-foreground">{d.origen} → {d.destino}</p>
                  <p className="text-muted-foreground">Total: {d.totalViajes} · Retraso: {d.x} · Media: {d.y}%</p>
                </div>
              );
            }}
          />
          <Scatter dataKey="y" fill="hsl(4 80% 52%)" fillOpacity={0.7} />
        </RechartsScatter>
      </ResponsiveContainer>
    </div>
  );
}
