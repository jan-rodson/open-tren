import { useMemo } from "react";
import { ScatterChart as RechartsScatter, Scatter, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ZAxis, Cell } from "recharts";
import { CirculacionComputed } from "@/types/train";
import { getServiceColor } from "@/lib/service-colors";
import { useChartColors } from "@/lib/chart-theme";

interface Props {
  data: CirculacionComputed[];
}

export function RouteScatterChart({ data }: Props) {
  const colors = useChartColors();

  const { points, tipos } = useMemo(() => {
    const routeMap = new Map<string, { origen: string; destino: string; tipo: string; total: number; delayed: number; totalPct: number }>();

    data.forEach((c) => {
      const key = `${c.rutas?.origen_nombre}-${c.rutas?.destino_nombre}-${c.rutas?.tipo_servicio}`;
      const existing = routeMap.get(key) || {
        origen: c.rutas?.origen_nombre ?? "",
        destino: c.rutas?.destino_nombre ?? "",
        tipo: c.rutas?.tipo_servicio ?? "",
        total: 0,
        delayed: 0,
        totalPct: 0,
      };
      existing.total++;
      if (c.delay_minutos > 2) {
        existing.delayed++;
        existing.totalPct += c.delay_pct_trayecto;
      }
      routeMap.set(key, existing);
    });

    const tipoSet = new Set<string>();
    const points = Array.from(routeMap.values()).map((r) => {
      tipoSet.add(r.tipo);
      const yVal = r.delayed > 0 ? Math.round((r.totalPct / r.delayed) * 10) / 10 : 0;
      return {
        x: r.delayed,
        y: yVal,
        sqrtY: Math.sqrt(yVal),
        origen: r.origen,
        destino: r.destino,
        tipo: r.tipo,
        totalViajes: r.total,
        fill: getServiceColor(r.tipo),
      };
    });

    return { points, tipos: Array.from(tipoSet) };
  }, [data]);

  return (
    <div>
      <p className="mb-4 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">Fiabilidad por ruta — escala √</p>
      <ResponsiveContainer width="100%" height={280}>
        <RechartsScatter data={points}>
          <CartesianGrid strokeDasharray="3 3" stroke={colors.grid} />
          <XAxis type="number" dataKey="x" name="Viajes con retraso" stroke={colors.axis} fontSize={10} tickLine={false} axisLine={false} domain={[0, 'dataMax']} allowDecimals={false} label={{ value: "Viajes con retraso", position: "insideBottom", offset: -2, style: { fontSize: 10, fill: colors.axis } }} />
          <YAxis type="number" dataKey="sqrtY" name="% retraso medio" stroke={colors.axis} fontSize={10} tickLine={false} axisLine={false} domain={[0, 'dataMax']} tickFormatter={(v: number) => `${Math.round(v * v)}%`} label={{ value: "% retraso medio (√)", angle: -90, position: "insideLeft", style: { fontSize: 10, fill: colors.axis } }} />
          <ZAxis dataKey="totalViajes" range={[30, 300]} name="Total viajes" />
          <Tooltip
            content={({ payload }) => {
              if (!payload?.length) return null;
              const d = payload[0].payload;
              return (
                <div className="rounded border border-border bg-popover px-3 py-2 text-xs shadow-lg">
                  <p className="font-medium text-popover-foreground">{d.origen} → {d.destino}</p>
                  <p className="text-muted-foreground">{d.tipo} · Total: {d.totalViajes} · Con retraso: {d.x} · Media: {d.y}%</p>
                </div>
              );
            }}
          />
          <Scatter dataKey="sqrtY" fill="hsl(207 70% 55%)">
            {points.map((p, i) => (
              <Cell key={i} fill={p.fill} fillOpacity={0.7} />
            ))}
          </Scatter>
        </RechartsScatter>
      </ResponsiveContainer>
      <div className="mt-2 flex flex-wrap gap-3">
        {tipos.map((t) => (
          <span key={t} className="flex items-center gap-1 text-[10px] text-muted-foreground">
            <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: getServiceColor(t) }} />
            {t}
          </span>
        ))}
      </div>
    </div>
  );
}
