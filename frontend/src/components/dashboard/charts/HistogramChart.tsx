import { useMemo } from "react";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import { CirculacionComputed } from "@/types/train";
import { getServiceColor } from "@/lib/service-colors";
import { useChartColors } from "@/lib/chart-theme";

interface Props {
  data: CirculacionComputed[];
}

/** Un tramo del histograma: rango, totales y un conteo por tipo de servicio. */
type FilaHistograma = {
  range: string;
  from: number;
  _total: number;
  _sqrtTotal: number;
} & Record<string, string | number>;

export function HistogramChart({ data }: Props) {
  const colors = useChartColors();

  const { chartData, serviceTypes } = useMemo(() => {
    const delays = data.map((c) => ({ delay: c.delay_minutos, tipo: c.rutas?.tipo_servicio ?? "Desconocido" }));
    const maxDelay = Math.max(...delays.map((d) => d.delay), 0);

    const typesSet = new Set(delays.map((d) => d.tipo));
    const serviceTypes = Array.from(typesSet).sort();

    const binSize = Math.ceil(maxDelay / 5) > 20 ? 10 : 5;
    const maxBin = Math.ceil(maxDelay / binSize) * binSize;

    const bins: FilaHistograma[] = [];
    for (let i = 0; i <= maxBin; i += binSize) {
      const upper = i + binSize;
      const bin: FilaHistograma = { range: `${i}–${upper}`, from: i, _total: 0, _sqrtTotal: 0 };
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
      const emptyBin: FilaHistograma = { range: "0–5", from: 0, _total: 0, _sqrtTotal: 0 };
      serviceTypes.forEach((t) => (emptyBin[t] = 0));
      bins.push(emptyBin);
    }

    return { chartData: bins, serviceTypes };
  }, [data]);

  const yTicks = useMemo(() => {
    const maxCount = Math.max(...chartData.map((d) => d._total), 1);
    const candidates = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000];
    return candidates.filter((v) => v <= maxCount).map((v) => Math.sqrt(v));
  }, [chartData]);

  const sqrtData = useMemo(() => {
    return chartData.map((bin) => {
      const entry: FilaHistograma = {
        range: bin.range,
        from: bin.from,
        _total: bin._total,
        _sqrtTotal: bin._sqrtTotal,
      };
      const total = bin._total;
      if (total === 0) {
        serviceTypes.forEach((t) => (entry[t] = 0));
      } else {
        const sqrtTotal = Math.sqrt(total);
        serviceTypes.forEach((t) => {
          entry[t] = total > 0 ? ((bin[t] as number) / total) * sqrtTotal : 0;
        });
      }
      return entry;
    });
  }, [chartData, serviceTypes]);

  return (
    <div>
      <p className="mb-4 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">Distribución de retrasos</p>
      <ResponsiveContainer width="100%" height={280}>
        <BarChart data={sqrtData}>
          <CartesianGrid strokeDasharray="3 3" stroke={colors.grid} vertical={false} />
          <XAxis dataKey="range" stroke={colors.axis} fontSize={9} tickLine={false} axisLine={false} interval="preserveStartEnd" angle={-45} textAnchor="end" height={50} label={{ value: "Retraso (min)", position: "insideBottom", offset: 0, fontSize: 10, fill: colors.axis }} />
          <YAxis
            stroke={colors.axis}
            fontSize={10}
            tickLine={false}
            axisLine={false}
            ticks={yTicks}
            // Sin esto, el eje acaba en la última marca y corta las barras que la pasan.
            domain={[0, "dataMax"]}
            tickFormatter={(v: number) => String(Math.round(v * v))}
            label={{ value: "Nº de trenes (escala √)", angle: -90, position: "insideLeft", offset: 10, fontSize: 10, fill: colors.axis, style: { textAnchor: "middle" } }}
          />
          <Tooltip
            content={({ active, payload, label }) => {
              if (!active || !payload?.length) return null;
              const bin = chartData.find((b) => b.range === label);
              if (!bin) return null;
              const entries = serviceTypes
                .map((t) => ({ tipo: t, count: bin[t] as number }))
                .filter((e) => e.count > 0)
                .sort((a, b) => b.count - a.count);
              return (
                <div className="rounded border border-border bg-popover px-3 py-2 text-xs shadow-lg">
                  <p className="text-muted-foreground mb-1">{label} min</p>
                  <p className="font-semibold text-popover-foreground mb-1">Total: {bin._total}</p>
                  {entries.map((e) => (
                    <div key={e.tipo} className="flex items-center gap-1.5 text-popover-foreground">
                      <span className="w-2 h-2 rounded-sm inline-block" style={{ backgroundColor: getServiceColor(e.tipo) }} />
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
