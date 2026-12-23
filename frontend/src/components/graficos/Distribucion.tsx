import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";
import { colorServicio } from "@/lib/colores";
import { distribucion, ejeX, ejeY, Intervalo, REJILLA, tiposDe } from "@/lib/graficos";
import { TrenMedido } from "@/tipos";
import { Globo, Grafico, Muestra } from "./comunes";

const minutos = ({ nombre }: Intervalo) => (nombre === "Antes" ? "Antes de su hora" : `${nombre} minutos`);

/** Cuántos trenes hay de cada retraso. */
export function Distribucion({ trenes }: { trenes: TrenMedido[] }) {
  const intervalos = useMemo(() => distribucion(trenes), [trenes]);
  const tipos = useMemo(() => tiposDe(trenes), [trenes]);

  return (
    <Grafico
      titulo="Distribución de retrasos"
      leyenda={tipos}
      columnas={["Retraso", "Trenes", ...tipos]}
      filas={intervalos.map((intervalo) => [
        minutos(intervalo),
        intervalo.total,
        ...tipos.map((tipo) => intervalo.trenes[tipo] ?? 0),
      ])}
    >
      <BarChart data={intervalos}>
        <CartesianGrid {...REJILLA} vertical={false} />
        <XAxis dataKey="nombre" {...ejeX("Retraso (min)")} interval="preserveStartEnd" />
        <YAxis {...ejeY("Nº de trenes")} allowDecimals={false} />
        <Tooltip
          content={({ active, payload }) => {
            const intervalo = payload?.[0]?.payload as Intervalo | undefined;
            if (!active || !intervalo) return null;
            const cuentas = Object.entries(intervalo.trenes).sort(([, a], [, b]) => b - a);
            return (
              <Globo titulo={minutos(intervalo)}>
                <p>Total: {intervalo.total}</p>
                {cuentas.map(([tipo, cuantos]) => (
                  <p key={tipo} className="flex items-center gap-1.5">
                    <Muestra tipo={tipo} /> {tipo}: {cuantos}
                  </p>
                ))}
              </Globo>
            );
          }}
        />
        {tipos.map((tipo) => (
          <Bar
            key={tipo}
            stackId="tipos"
            fill={colorServicio(tipo)}
            dataKey={({ trenes }: Intervalo) => trenes[tipo] ?? 0}
          />
        ))}
      </BarChart>
    </Grafico>
  );
}
