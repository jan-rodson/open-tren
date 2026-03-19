import { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

const COLORS = ["hsl(152 55% 50%)", "hsl(38 65% 60%)", "hsl(4 80% 52%)"];

export function HistogramChart({ data }: Props) {
  const chartData = useMemo(() => {
    let puntual = 0, leve = 0, grave = 0;
    data.forEach((c) => {
      if (c.delay_minutos <= 2) puntual++;
      else if (c.delay_minutos <= 10) leve++;
      else grave++;
    });
    const total = data.length || 1;
    return [
      { name: "Puntual ≤2min", count: puntual, pct: ((puntual / total) * 100).toFixed(1) },
      { name: "Leve 2–10min", count: leve, pct: ((leve / total) * 100).toFixed(1) },
      { name: "Grave >10min", count: grave, pct: ((grave / total) * 100).toFixed(1) },
    ];
  }, [data]);

  return (
    <div>
      <p className="mb-4 text-xs font-medium text-muted-foreground">Distribución de retrasos</p>
      <ResponsiveContainer width="100%" height={240}>
        <BarChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14%)" vertical={false} />
          <XAxis dataKey="name" stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <YAxis stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={{ backgroundColor: "hsl(0 0% 8%)", border: "1px solid hsl(0 0% 14%)", borderRadius: 4, fontSize: 11 }}
            formatter={(value: number, _name: string, props: any) => [`${value} (${props.payload.pct}%)`, "Trenes"]}
          />
          <Bar dataKey="count" name="Trenes" radius={[2, 2, 0, 0]} barSize={32}>
            {chartData.map((_, i) => (
              <Cell key={i} fill={COLORS[i]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
