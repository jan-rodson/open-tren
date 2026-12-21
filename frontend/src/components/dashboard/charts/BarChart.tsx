import { useMemo } from "react";
import { BarChart as RechartsBar, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { CirculacionComputed } from "@/types/train";
import { getServiceColor } from "@/lib/service-colors";
import { useChartColors } from "@/lib/chart-theme";

interface Props {
  data: CirculacionComputed[];
}

export function ServiceBarChart({ data }: Props) {
  const colors = useChartColors();

  const chartData = useMemo(() => {
    const map = new Map<string, { total: number; delaySum: number }>();
    data.forEach((c) => {
      const tipo = c.rutas?.tipo_servicio ?? "Desconocido";
      const existing = map.get(tipo) || { total: 0, delaySum: 0 };
      existing.total++;
      existing.delaySum += c.delay_minutos;
      map.set(tipo, existing);
    });
    return Array.from(map.entries()).map(([tipo, v]) => ({
      tipo,
      retrasoMedio: Math.round((v.delaySum / v.total) * 10) / 10,
    }));
  }, [data]);

  return (
    <div>
      <p className="mb-4 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">Retraso medio por tipo de servicio</p>
      <ResponsiveContainer width="100%" height={Math.max(280, chartData.length * 28)}>
        <RechartsBar data={chartData} layout="vertical">
          <CartesianGrid strokeDasharray="3 3" stroke={colors.grid} horizontal={false} />
          <XAxis type="number" stroke={colors.axis} fontSize={10} tickLine={false} axisLine={false} label={{ value: "Retraso medio (min)", position: "insideBottom", offset: -2, fontSize: 10, fill: colors.axis }} />
          <YAxis type="category" dataKey="tipo" stroke={colors.axis} fontSize={10} tickLine={false} axisLine={false} width={80} />
          <Tooltip
            contentStyle={{ backgroundColor: colors.tooltipBg, border: `1px solid ${colors.tooltipBorder}`, borderRadius: 4, fontSize: 11, color: colors.tooltipText }}
            labelStyle={{ color: colors.tooltipMuted }}
            itemStyle={{ color: colors.tooltipText }}
          />
          <Bar dataKey="retrasoMedio" name="Retraso medio (min)" radius={[0, 2, 2, 0]} barSize={16}>
            {chartData.map((entry) => (
              <Cell key={entry.tipo} fill={getServiceColor(entry.tipo)} />
            ))}
          </Bar>
        </RechartsBar>
      </ResponsiveContainer>
    </div>
  );
}
