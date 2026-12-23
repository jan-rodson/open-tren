import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useChartColors } from "@/lib/chart-theme";
import { horaMadrid } from "@/lib/fechas";
import { ParadaSeguida } from "@/lib/mapa";

const LARGO_NOMBRE = 24;

/** Marcas del eje: el cero y, como mucho, cuatro pasos redondos hasta el retraso máximo. */
function marcasEje(paradas: ParadaSeguida[]): number[] {
  const retrasos = paradas.flatMap((p) => p.retraso ?? []);
  const maximo = Math.max(5, ...retrasos);
  const minimo = Math.min(0, ...retrasos);
  const paso = [5, 10, 15, 30, 60, 120].find((p) => (maximo - minimo) / p <= 4) ?? 240;
  const desde = Math.floor(minimo / paso);
  const hasta = Math.ceil(maximo / paso);
  return Array.from({ length: hasta - desde + 1 }, (_, i) => (desde + i) * paso);
}

/** Evolución del retraso a lo largo del viaje, parada a parada. */
export function GraficoRetraso({ paradas }: { paradas: ParadaSeguida[] }) {
  const colors = useChartColors();
  const marcas = marcasEje(paradas);
  const nombre = (orden: number) => {
    const completo = paradas.find((p) => p.orden === orden)?.parada.nombre ?? "";
    return completo.length > LARGO_NOMBRE ? `${completo.slice(0, LARGO_NOMBRE - 1).trimEnd()}…` : completo;
  };

  return (
    <div>
      <p className="mb-2 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
        Retraso por parada (min)
      </p>
      <ResponsiveContainer width="100%" height={160}>
        <LineChart data={paradas} margin={{ top: 8, right: 8, bottom: 0, left: -24 }}>
          <CartesianGrid stroke={colors.grid} vertical={false} />
          <XAxis
            dataKey="orden"
            stroke={colors.axis}
            fontSize={10}
            tickLine={false}
            axisLine={false}
            // Solo el origen y el destino: los nombres de las demás no caben.
            ticks={[paradas[0].orden, paradas[paradas.length - 1].orden]}
            interval={0}
            tick={({ x, y, payload, index }) => (
              <text x={x} y={y} dy={10} fontSize={10} fill={colors.tooltipMuted} textAnchor={index === 0 ? "start" : "end"}>
                {nombre(payload.value)}
              </text>
            )}
          />
          <YAxis
            stroke={colors.axis}
            fontSize={10}
            tickLine={false}
            axisLine={false}
            ticks={marcas}
            domain={[marcas[0], marcas[marcas.length - 1]]}
          />
          <ReferenceLine y={0} stroke={colors.axis} />
          <Tooltip
            content={({ active, payload }) => {
              const parada = payload?.[0]?.payload as ParadaSeguida | undefined;
              if (!active || !parada || parada.retraso === null) return null;
              return (
                <div className="rounded border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-lg">
                  <p className="font-semibold">
                    {parada.retraso > 0 ? `+${parada.retraso} min` : "En hora"}
                    {parada.estado === "proxima" && " (previsto)"}
                    {parada.estimado && " (estimado)"}
                  </p>
                  <p className="text-muted-foreground">
                    {parada.parada.nombre} · {horaMadrid(parada.llegada)}
                  </p>
                </div>
              );
            }}
          />
          <Line
            dataKey="retraso"
            type="linear"
            stroke="hsl(var(--color-blue))"
            strokeWidth={2}
            dot={{ r: 4, fill: "hsl(var(--color-blue))", stroke: "hsl(var(--background))", strokeWidth: 1.5 }}
            activeDot={{ r: 5 }}
            connectNulls
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
