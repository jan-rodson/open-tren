import { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

const COLORS = ["hsl(160 60% 45%)", "hsl(42 51% 80%)", "hsl(357 100% 45%)"];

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
      { name: "Puntual (≤2 min)", count: puntual, pct: ((puntual / total) * 100).toFixed(1) },
      { name: "Leve (2–10 min)", count: leve, pct: ((leve / total) * 100).toFixed(1) },
      { name: "Grave (>10 min)", count: grave, pct: ((grave / total) * 100).toFixed(1) },
    ];
  }, [data]);

  return (
    <Card className="bg-card border-border">
      <CardHeader className="pb-2">
        <CardTitle className="text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">Distribución de retrasos</CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(220 15% 16%)" />
            <XAxis dataKey="name" stroke="hsl(220 10% 45%)" fontSize={10} />
            <YAxis stroke="hsl(220 10% 45%)" fontSize={10} />
            <Tooltip
              contentStyle={{ backgroundColor: "hsl(220 18% 10%)", border: "1px solid hsl(220 15% 16%)", borderRadius: 8, fontSize: 11 }}
              formatter={(value: number, _name: string, props: any) => [`${value} (${props.payload.pct}%)`, "Trenes"]}
            />
            <Bar dataKey="count" name="Trenes" radius={[3, 3, 0, 0]}>
              {chartData.map((_, i) => (
                <Cell key={i} fill={COLORS[i]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
