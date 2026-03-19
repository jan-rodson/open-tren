import { useMemo } from "react";
import { LineChart as RechartsLine, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

const LINE_COLORS = ["hsl(4 80% 52%)", "hsl(207 70% 55%)", "hsl(152 55% 50%)", "hsl(38 65% 60%)", "hsl(21 54% 50%)"];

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
    <div>
      <p className="mb-4 text-xs font-medium text-muted-foreground">Evolución temporal del retraso</p>
      <ResponsiveContainer width="100%" height={240}>
        <RechartsLine data={chartData}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14%)" />
          <XAxis dataKey="fecha" stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <YAxis stroke="hsl(0 0% 35%)" fontSize={10} tickLine={false} axisLine={false} />
          <Tooltip
            contentStyle={{ backgroundColor: "hsl(0 0% 8%)", border: "1px solid hsl(0 0% 14%)", borderRadius: 4, fontSize: 11 }}
          />
          <Legend wrapperStyle={{ fontSize: 10 }} />
          {tipos.map((tipo, i) => (
            <Line
              key={tipo}
              type="monotone"
              dataKey={tipo}
              stroke={LINE_COLORS[i % LINE_COLORS.length]}
              strokeWidth={1.5}
              dot={false}
              connectNulls
            />
          ))}
        </RechartsLine>
      </ResponsiveContainer>
    </div>
  );
}
