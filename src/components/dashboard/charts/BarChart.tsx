import { useMemo } from "react";
import { BarChart as RechartsBar, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { CirculacionComputed } from "@/types/train";
import { getServiceColor } from "@/lib/service-colors";

interface Props {
  data: CirculacionComputed[];
}

export function ServiceBarChart({ data }: Props) {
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
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14%)" horizontal={false} />
          <XAxis type="number" stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <YAxis type="category" dataKey="tipo" stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} width={80} />
          <Tooltip
            contentStyle={{ backgroundColor: "hsl(0 0% 8%)", border: "1px solid hsl(0 0% 14%)", borderRadius: 4, fontSize: 11, color: "hsl(0 0% 90%)" }}
            labelStyle={{ color: "hsl(0 0% 80%)" }}
            itemStyle={{ color: "hsl(0 0% 90%)" }}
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
