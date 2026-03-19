import { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

export function HistogramChart({ data }: Props) {
  const chartData = useMemo(() => {
    const delays = data.map((c) => c.delay_minutos);
    const maxDelay = Math.max(...delays, 0);

    const binSize = Math.ceil(maxDelay / 5) > 20 ? 10 : 5;
    const maxBin = Math.ceil(maxDelay / binSize) * binSize;

    const bins: { range: string; count: number; sqrtCount: number; from: number }[] = [];
    for (let i = 0; i <= maxBin; i += binSize) {
      const upper = i + binSize;
      const count = delays.filter((d) => d >= i && d < upper).length;
      bins.push({
        range: `${i}–${upper}`,
        from: i,
        count,
        sqrtCount: Math.sqrt(count),
      });
    }

    if (bins.length === 0) bins.push({ range: "0–5", from: 0, count: 0, sqrtCount: 0 });

    return bins;
  }, [data]);

  // Generate nice tick values for sqrt scale
  const yTicks = useMemo(() => {
    const maxCount = Math.max(...chartData.map((d) => d.count), 1);
    const candidates = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000];
    return candidates.filter((v) => v <= maxCount).map((v) => Math.sqrt(v));
  }, [chartData]);

  return (
    <div>
      <p className="mb-4 text-xs font-medium text-muted-foreground">Distribución de retrasos (min) — escala √</p>
      <ResponsiveContainer width="100%" height={240}>
        <BarChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14%)" vertical={false} />
          <XAxis dataKey="range" stroke="hsl(0 0% 35%)" fontSize={9} tickLine={false} axisLine={false} interval={0} angle={-45} textAnchor="end" height={40} />
          <YAxis
            dataKey="sqrtCount"
            stroke="hsl(0 0% 35%)"
            fontSize={10}
            tickLine={false}
            axisLine={false}
            ticks={yTicks}
            tickFormatter={(v: number) => String(Math.round(v * v))}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "hsl(0 0% 8%)",
              border: "1px solid hsl(0 0% 14%)",
              borderRadius: 4,
              fontSize: 11,
              color: "hsl(0 0% 90%)",
            }}
            labelStyle={{ color: "hsl(0 0% 80%)" }}
            itemStyle={{ color: "hsl(0 0% 90%)" }}
            formatter={(_v: number, _name: string, props: any) => [`${props.payload.count} trenes`, "Cantidad"]}
          />
          <Bar dataKey="sqrtCount" name="Trenes" radius={[2, 2, 0, 0]}>
            {chartData.map((entry) => (
              <Cell
                key={entry.range}
                fill={
                  entry.from < 2 ? "hsl(152 55% 50%)" :
                  entry.from < 10 ? "hsl(38 65% 60%)" :
                  "hsl(4 80% 52%)"
                }
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
