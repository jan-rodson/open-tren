import { useMemo } from "react";
import { CartesianGrid, Cell, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { colorServicio } from "@/lib/colores";
import { ejeX, ejeY, Fiabilidad, fiabilidadRutas, REJILLA, tiposDe } from "@/lib/graficos";
import { decimal, textoRuta } from "@/lib/trenes";
import { TrenMedido } from "@/tipos";
import { Globo, Grafico } from "./comunes";

/** Final del eje, en % del viaje. Las pocas rutas que lo pasan se quedan en él: si no, aplastarían a las demás. */
const TOPE = 50;

/** Un punto por ruta: cuántas veces se retrasa y cuánto, en proporción a lo que dura el viaje. */
export function FiabilidadRutas({ trenes }: { trenes: TrenMedido[] }) {
  const rutas = useMemo(() => fiabilidadRutas(trenes), [trenes]);
  const tipos = useMemo(() => tiposDe(trenes), [trenes]);

  return (
    <Grafico
      titulo="Fiabilidad por ruta"
      leyenda={tipos}
      columnas={["Ruta", "Tipo", "Trenes", "Con 5 min o más", "Retraso medio de esos, en % del viaje"]}
      filas={rutas.map(({ ruta, tipo, total, tarde, porcentaje }) => [
        ruta ? textoRuta(ruta) : "Sin ruta",
        tipo,
        total,
        tarde,
        tarde ? `${decimal(porcentaje)}%` : "—",
      ])}
    >
      {/* Con menos margen, los círculos de los bordes salen cortados. */}
      <ScatterChart margin={{ top: 10, right: 15, bottom: 5, left: 5 }}>
        <CartesianGrid {...REJILLA} />
        <XAxis type="number" dataKey="tarde" {...ejeX("Trenes con 5 min o más de retraso")} allowDecimals={false} />
        <YAxis
          type="number"
          dataKey={({ porcentaje }: Fiabilidad) => Math.min(porcentaje, TOPE)}
          {...ejeY("Retraso medio (% del viaje)")}
          width={90}
          domain={[0, TOPE]}
          tickCount={6}
          // Con espacios normales, el texto se parte en dos líneas.
          tickFormatter={(marca: number) => (marca === TOPE ? `${marca}%\u00a0o\u00a0más` : `${marca}%`)}
        />
        <ZAxis dataKey="total" range={[30, 300]} />
        <Tooltip
          content={({ active, payload }) => {
            const ruta = payload?.[0]?.payload as Fiabilidad | undefined;
            if (!active || !ruta) return null;
            return (
              <Globo titulo={ruta.ruta ? textoRuta(ruta.ruta) : ruta.tipo}>
                {ruta.tipo} · Total: {ruta.total} · Con 5 min o más: {ruta.tarde} · Media: {decimal(ruta.porcentaje)}%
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
