import { useMemo } from "react";
import { LineChart as RechartsLine, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

const LINE_COLORS = ["hsl(357 100% 45%)", "hsl(45 93% 47%)", "hsl(142 71% 45%)", "hsl(220 70% 55%)", "hsl(280 60% 55%)"];

export function TemporalLineChart({ data }: Props) {
  const { chartData, tipos } = useMemo(() => {
    const dateMap = new Map<string, Map<string, { sum: number; count: number }>>();
    const tipoSet = new Set<string>();

    data.forEach((c) => {
      const fecha = c.fecha ?? "unknown";
      const tipo = c.rutas?.tipo_servicio ?? "Desconocido";
      tipoSet.add(tipo);
      if (!dateMap.has(fecha)) dateMap.set(fecha, new Map());
      const tipoMap = dateMap.get(fecha)!;
      const existing = tipoMap.get(tipo) || { sum: 0, count: 0 };
      existing.sum += c.delay_minutos;
      existing.count++;
      tipoMap.set(tipo, existing);
    });

    const tipos = Array.from(tipoSet);
    const entries = Array.from(dateMap.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([fecha, tipoMap]) => {
        const row: Record<string, any> = { fecha };
        tipos.forEach((t) => {
          const v = tipoMap.get(t);
          row[t] = v ? Math.round((v.sum / v.count) * 10) / 10 : null;
        });
        return row;
      });

    return { chartData: entries, tipos };
  }, [data]);

  return (
    <Card className="bg-card border-border">
      <CardHeader className="pb-2">
        <CardTitle className="text-xs uppercase tracking-[0.15em] font-medium text-muted-foreground">Evolución temporal del retraso</CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={300}>
          <RechartsLine data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(230 14% 22%)" />
            <XAxis dataKey="fecha" stroke="hsl(220 9% 46%)" fontSize={11} />
            <YAxis stroke="hsl(220 9% 46%)" fontSize={11} />
            <Tooltip
              contentStyle={{ backgroundColor: "hsl(230 18% 13%)", border: "1px solid hsl(230 14% 22%)", borderRadius: 8, fontSize: 12 }}
            />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            {tipos.map((tipo, i) => (
              <Line
                key={tipo}
                type="monotone"
                dataKey={tipo}
                stroke={LINE_COLORS[i % LINE_COLORS.length]}
                strokeWidth={2}
                dot={false}
                connectNulls
              />
            ))}
          </RechartsLine>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
