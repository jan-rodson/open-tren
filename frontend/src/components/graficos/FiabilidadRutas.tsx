import { useMemo } from "react";
import { CartesianGrid, Cell, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { colorServicio } from "@/lib/colores";
import { EJE, Fiabilidad, fiabilidadRutas, REJILLA, tiposDe } from "@/lib/graficos";
import { decimal, textoRuta } from "@/lib/trenes";
import { TrenMedido } from "@/tipos";
import { Globo, Grafico } from "./comunes";

/** Un punto por ruta: cuántas veces se retrasa y cuánto, en proporción a lo que dura el viaje. */
export function FiabilidadRutas({ trenes }: { trenes: TrenMedido[] }) {
  const rutas = useMemo(() => fiabilidadRutas(trenes), [trenes]);
  const tipos = useMemo(() => tiposDe(trenes), [trenes]);

  return (
    <Grafico
      titulo="Fiabilidad por ruta"
      leyenda={tipos}
      columnas={["Ruta", "Tipo", "Trenes", "Con retraso", "Retraso medio de esos, en % del viaje"]}
      filas={rutas.map(({ ruta, tipo, total, tarde, porcentaje }) => [
        ruta ? textoRuta(ruta) : "Sin ruta",
        tipo,
        total,
        tarde,
        tarde ? `${decimal(porcentaje)}%` : "—",
      ])}
    >
      <ScatterChart>
        <CartesianGrid {...REJILLA} />
        <XAxis type="number" dataKey="tarde" {...EJE} domain={[0, "dataMax"]} allowDecimals={false} label={{ value: "Viajes con retraso", position: "insideBottom", offset: -2, fontSize: 10, fill: EJE.stroke }} />
        <YAxis
          type="number"
          dataKey={({ porcentaje }: Fiabilidad) => Math.sqrt(porcentaje)}
          {...EJE}
          domain={[0, "dataMax"]}
          tickFormatter={(raiz: number) => `${Math.round(raiz * raiz)}%`}
          label={{ value: "% retraso medio (√)", angle: -90, position: "insideLeft", fontSize: 10, fill: EJE.stroke }}
        />
        <ZAxis dataKey="total" range={[30, 300]} />
        <Tooltip
          content={({ active, payload }) => {
            const ruta = payload?.[0]?.payload as Fiabilidad | undefined;
            if (!active || !ruta) return null;
            return (
              <Globo titulo={ruta.ruta ? textoRuta(ruta.ruta) : ruta.tipo}>
                {ruta.tipo} · Total: {ruta.total} · Con retraso: {ruta.tarde} · Media: {decimal(ruta.porcentaje)}%
              </Globo>
            );
          }}
        />
        <Scatter data={rutas}>
          {rutas.map(({ tipo }, i) => (
            <Cell key={i} fill={colorServicio(tipo)} fillOpacity={0.7} />
          ))}
        </Scatter>
      </ScatterChart>
    </Grafico>
  );
}
