import { useMemo } from "react";
import { ScatterChart as RechartsScatter, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ZAxis } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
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
    <Card className="bg-card border-border">
      <CardHeader className="pb-2">
        <CardTitle className="text-xs uppercase tracking-[0.15em] font-medium text-muted-foreground">Fiabilidad por ruta</CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={300}>
          <RechartsScatter data={points}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(230 14% 22%)" />
            <XAxis dataKey="x" name="Viajes con retraso" stroke="hsl(220 9% 46%)" fontSize={11} />
            <YAxis dataKey="y" name="Retraso medio %" stroke="hsl(220 9% 46%)" fontSize={11} />
            <ZAxis range={[40, 400]} />
            <Tooltip
              cursor={{ strokeDasharray: "3 3" }}
              contentStyle={{ backgroundColor: "hsl(230 18% 13%)", border: "1px solid hsl(230 14% 22%)", borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: "white" }}
              content={({ payload }) => {
                if (!payload?.length) return null;
                const d = payload[0].payload;
                return (
                  <div className="rounded-lg border border-border bg-card p-2 text-xs">
                    <p className="font-medium text-foreground">{d.origen} → {d.destino}</p>
                    <p className="text-muted-foreground">Tipo: {d.tipo}</p>
                    <p className="text-muted-foreground">Total viajes: {d.totalViajes}</p>
                    <p className="text-muted-foreground">Con retraso: {d.x}</p>
                    <p className="text-muted-foreground">Retraso medio: {d.y}%</p>
                  </div>
                );
              }}
            />
            <Scatter dataKey="y" fill="hsl(357 100% 45%)" />
          </RechartsScatter>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
