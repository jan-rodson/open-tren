import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Tooltip, XAxis, YAxis } from "recharts";
import { colorServicio } from "@/lib/colores";
import { EJE, REJILLA, retrasoPorTipo } from "@/lib/graficos";
import { decimal } from "@/lib/trenes";
import { TrenMedido } from "@/tipos";
import { Globo, Grafico } from "./comunes";

export function RetrasoPorTipo({ trenes }: { trenes: TrenMedido[] }) {
  const tipos = useMemo(() => retrasoPorTipo(trenes), [trenes]);

  return (
    <Grafico
      titulo="Retraso medio por tipo de servicio"
      alto={Math.max(280, tipos.length * 28)}
      columnas={["Tipo de servicio", "Retraso medio (min)"]}
      filas={tipos.map(({ tipo, retraso }) => [tipo, decimal(retraso)])}
    >
      <BarChart data={tipos} layout="vertical">
        <CartesianGrid {...REJILLA} horizontal={false} />
        <XAxis type="number" {...EJE} label={{ value: "Retraso medio (min)", position: "insideBottom", offset: -2, fontSize: 10, fill: EJE.stroke }} />
        <YAxis type="category" dataKey="tipo" width={80} {...EJE} />
        <Tooltip
          content={({ active, payload }) => {
            const barra = payload?.[0]?.payload as (typeof tipos)[number] | undefined;
            return active && barra ? <Globo titulo={barra.tipo}>{decimal(barra.retraso)} min de media</Globo> : null;
          }}
        />
        <Bar dataKey="retraso" radius={[0, 2, 2, 0]} barSize={16}>
          {tipos.map(({ tipo }) => (
            <Cell key={tipo} fill={colorServicio(tipo)} />
          ))}
        </Bar>
      </BarChart>
    </Grafico>
  );
}
