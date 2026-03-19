import { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

const COLORS = ["hsl(142 71% 45%)", "hsl(45 93% 47%)", "hsl(357 100% 45%)"];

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
        <CardTitle className="text-xs uppercase tracking-[0.15em] font-medium text-muted-foreground">Distribución de retrasos</CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(230 14% 22%)" />
            <XAxis dataKey="name" stroke="hsl(220 9% 46%)" fontSize={11} />
            <YAxis stroke="hsl(220 9% 46%)" fontSize={11} />
            <Tooltip
              contentStyle={{ backgroundColor: "hsl(230 18% 13%)", border: "1px solid hsl(230 14% 22%)", borderRadius: 8, fontSize: 12 }}
              formatter={(value: number, _name: string, props: any) => [`${value} (${props.payload.pct}%)`, "Trenes"]}
            />
            <Bar dataKey="count" name="Trenes" radius={[4, 4, 0, 0]}>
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
