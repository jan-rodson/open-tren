import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { horaMadrid } from "@/lib/fechas";
import { EJE } from "@/lib/graficos";
import { ParadaSeguida } from "@/lib/mapa";
import { textoRetraso } from "@/lib/trenes";

const COLOR = "hsl(var(--color-blue))";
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

function acortar(nombre: string): string {
  return nombre.length > LARGO_NOMBRE ? `${nombre.slice(0, LARGO_NOMBRE - 1).trimEnd()}…` : nombre;
}

/** Evolución del retraso a lo largo del viaje, parada a parada. */
export function GraficoRetraso({ paradas }: { paradas: ParadaSeguida[] }) {
  const marcas = marcasEje(paradas);
  const [primera, ultima] = [paradas[0], paradas[paradas.length - 1]];

  return (
    <figure>
      <figcaption className="mb-2 text-xs uppercase tracking-[0.12em] text-muted-foreground">
        Retraso por parada (min)
      </figcaption>
      <ResponsiveContainer width="100%" height={160}>
        <LineChart data={paradas} margin={{ top: 8, right: 8, bottom: 0, left: -24 }}>
          <CartesianGrid stroke="hsl(var(--chart-grid))" vertical={false} />
          <XAxis
            dataKey="orden"
            {...EJE}
            // Solo el origen y el destino: los nombres de las demás no caben.
            ticks={[primera.orden, ultima.orden]}
            interval={0}
            tick={({ x, y, index }) => (
              <text x={x} y={y} dy={10} fontSize={EJE.fontSize} fill={EJE.stroke} textAnchor={index === 0 ? "start" : "end"}>
                {acortar((index === 0 ? primera : ultima).parada.nombre)}
              </text>
            )}
          />
          <YAxis {...EJE} ticks={marcas} domain={[marcas[0], marcas[marcas.length - 1]]} />
          <ReferenceLine y={0} stroke="hsl(var(--chart-axis))" />
          <Tooltip
            content={({ active, payload }) => {
              const parada = payload?.[0]?.payload as ParadaSeguida | undefined;
              if (!active || !parada || parada.retraso === null) return null;
              return (
                <div className="rounded border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-lg">
                  <p className="font-semibold">
                    {textoRetraso(parada.retraso)}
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
            stroke={COLOR}
            strokeWidth={2}
            dot={{ r: 4, fill: COLOR, stroke: "hsl(var(--background))", strokeWidth: 1.5 }}
            activeDot={{ r: 5 }}
            connectNulls
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </figure>
  );
}
