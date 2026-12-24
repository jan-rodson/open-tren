import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";
import { colorServicio } from "@/lib/colores";
import { distribucion, ejeX, ejeY, Intervalo, REJILLA, tiposDe } from "@/lib/graficos";
import { TrenMedido } from "@/tipos";
import { Globo, Grafico, Muestra } from "./comunes";

/** Cuántos trenes hay de cada retraso. */
export function Distribucion({ trenes }: { trenes: TrenMedido[] }) {
  const intervalos = useMemo(() => distribucion(trenes), [trenes]);
  const tipos = useMemo(() => tiposDe(trenes), [trenes]);

  return (
    <Grafico
      titulo="Distribución de retrasos"
      leyenda={tipos}
      columnas={["Retraso (min)", "Trenes", ...tipos]}
      filas={intervalos.map((intervalo) => [
        intervalo.nombre,
        intervalo.total,
        ...tipos.map((tipo) => intervalo.trenes[tipo] ?? 0),
      ])}
    >
      <BarChart data={intervalos}>
        <CartesianGrid {...REJILLA} vertical={false} />
        <XAxis
          dataKey="nombre"
          {...ejeX("Retraso (min)")}
          interval={0}
          // En un móvil no caben los nombres enteros.
          tickFormatter={(nombre: string) => nombre.replace("Menos de ", "<").replace(" o más", "+")}
        />
        <YAxis {...ejeY("Nº de trenes")} allowDecimals={false} />
        <Tooltip
          content={({ active, payload }) => {
            const intervalo = payload?.[0]?.payload as Intervalo | undefined;
            if (!active || !intervalo) return null;
            const cuentas = Object.entries(intervalo.trenes).sort(([, a], [, b]) => b - a);
            return (
              <Globo titulo={`${intervalo.nombre} minutos`}>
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
