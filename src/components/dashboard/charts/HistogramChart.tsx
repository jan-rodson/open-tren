import { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { CirculacionComputed } from "@/types/train";
import { getServiceColor } from "@/lib/service-colors";

interface Props {
  data: CirculacionComputed[];
}

export function HistogramChart({ data }: Props) {
  const { chartData, serviceTypes } = useMemo(() => {
    const delays = data.map((c) => ({ delay: c.delay_minutos, tipo: c.rutas?.tipo_servicio ?? "Desconocido" }));
    const maxDelay = Math.max(...delays.map((d) => d.delay), 0);

    // Collect all service types
    const typesSet = new Set(delays.map((d) => d.tipo));
    const serviceTypes = Array.from(typesSet).sort();

    const binSize = Math.ceil(maxDelay / 5) > 20 ? 10 : 5;
    const maxBin = Math.ceil(maxDelay / binSize) * binSize;

    const bins: Record<string, any>[] = [];
    for (let i = 0; i <= maxBin; i += binSize) {
      const upper = i + binSize;
      const bin: Record<string, any> = { range: `${i}–${upper}`, from: i };
      let totalCount = 0;
      serviceTypes.forEach((tipo) => {
        const count = delays.filter((d) => d.delay >= i && d.delay < upper && d.tipo === tipo).length;
        bin[tipo] = count;
        totalCount += count;
      });
      bin._total = totalCount;
      bin._sqrtTotal = Math.sqrt(totalCount);
      bins.push(bin);
    }

    if (bins.length === 0) {
      const emptyBin: Record<string, any> = { range: "0–5", from: 0, _total: 0, _sqrtTotal: 0 };
      serviceTypes.forEach((t) => (emptyBin[t] = 0));
      bins.push(emptyBin);
    }

    return { chartData: bins, serviceTypes };
  }, [data]);

  // Generate nice tick values for sqrt scale
  const yTicks = useMemo(() => {
    const maxCount = Math.max(...chartData.map((d) => d._total), 1);
    const candidates = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000];
    return candidates.filter((v) => v <= maxCount).map((v) => Math.sqrt(v));
  }, [chartData]);

  // Use sqrt stacking via a stackId — we need to transform data for sqrt scale
  const sqrtData = useMemo(() => {
    return chartData.map((bin) => {
      const entry: Record<string, any> = { range: bin.range, from: bin.from, _total: bin._total };
      const total = bin._total as number;
      if (total === 0) {
        serviceTypes.forEach((t) => (entry[t] = 0));
      } else {
        const sqrtTotal = Math.sqrt(total);
        // Proportional sqrt scaling
        serviceTypes.forEach((t) => {
          entry[t] = total > 0 ? ((bin[t] as number) / total) * sqrtTotal : 0;
        });
      }
      return entry;
    });
  }, [chartData, serviceTypes]);

  return (
    <div>
      <p className="mb-4 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">Distribución de retrasos (min) — escala √</p>
      <ResponsiveContainer width="100%" height={280}>
        <BarChart data={sqrtData}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14%)" vertical={false} />
          <XAxis dataKey="range" stroke="hsl(0 0% 35%)" fontSize={9} tickLine={false} axisLine={false} interval="preserveStartEnd" angle={-45} textAnchor="end" height={40} />
          <YAxis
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
            content={({ active, payload, label }) => {
              if (!active || !payload?.length) return null;
              const bin = chartData.find((b) => b.range === label);
              if (!bin) return null;
              const entries = serviceTypes
                .map((t) => ({ tipo: t, count: bin[t] as number }))
                .filter((e) => e.count > 0)
                .sort((a, b) => b.count - a.count);
              return (
                <div style={{ backgroundColor: "hsl(0 0% 8%)", border: "1px solid hsl(0 0% 14%)", borderRadius: 4, padding: "6px 10px", fontSize: 11, color: "hsl(0 0% 90%)" }}>
                  <p style={{ color: "hsl(0 0% 80%)", marginBottom: 4 }}>{label} min</p>
                  <p style={{ fontWeight: 600, marginBottom: 4 }}>Total: {bin._total}</p>
                  {entries.map((e) => (
                    <div key={e.tipo} style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 2 }}>
                      <span style={{ width: 8, height: 8, borderRadius: 2, backgroundColor: getServiceColor(e.tipo), display: "inline-block" }} />
                      <span>{e.tipo}: {e.count}</span>
                    </div>
                  ))}
                </div>
              );
            }}
          />
          {serviceTypes.map((tipo) => (
            <Bar key={tipo} dataKey={tipo} stackId="a" fill={getServiceColor(tipo)} radius={0} />
          ))}
        </BarChart>
      </ResponsiveContainer>
      {/* Mini legend */}
      <div className="flex flex-wrap gap-x-3 gap-y-1 mt-2 px-1">
        {serviceTypes.map((tipo) => (
          <div key={tipo} className="flex items-center gap-1">
            <span className="inline-block w-2 h-2 rounded-sm" style={{ backgroundColor: getServiceColor(tipo) }} />
            <span className="text-[9px] text-muted-foreground">{tipo}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
