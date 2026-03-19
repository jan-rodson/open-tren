import { useMemo } from "react";
import { BarChart as RechartsBar, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CirculacionComputed } from "@/types/train";

interface Props {
  data: CirculacionComputed[];
}

function getBarColor(delayMin: number): string {
  if (delayMin <= 2) return "hsl(160 60% 45%)";
  if (delayMin <= 10) return "hsl(38 80% 55%)";
  return "hsl(357 100% 45%)";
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
    <Card className="bg-card border-border">
      <CardHeader className="pb-2">
        <CardTitle className="text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">Retraso medio por tipo de servicio</CardTitle>
      </CardHeader>
      <CardContent>
        <ResponsiveContainer width="100%" height={280}>
          <RechartsBar data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(220 15% 16%)" />
            <XAxis dataKey="tipo" stroke="hsl(220 10% 45%)" fontSize={10} />
            <YAxis stroke="hsl(220 10% 45%)" fontSize={10} />
            <Tooltip
              contentStyle={{ backgroundColor: "hsl(220 18% 10%)", border: "1px solid hsl(220 15% 16%)", borderRadius: 8, fontSize: 11 }}
            />
            <Bar dataKey="retrasoMedio" name="Retraso medio (min)" radius={[3, 3, 0, 0]}>
              {chartData.map((entry, i) => (
                <Cell key={i} fill={getBarColor(entry.retrasoMedio)} />
              ))}
            </Bar>
          </RechartsBar>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
