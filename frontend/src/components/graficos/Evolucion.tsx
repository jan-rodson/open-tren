import { useMemo } from "react";
import { CartesianGrid, Line, LineChart, Tooltip, XAxis, YAxis } from "recharts";
import { colorServicio } from "@/lib/colores";
import { fechaCorta } from "@/lib/fechas";
import { Dia, EJE, ejeY, evolucion, REJILLA, tiposDe } from "@/lib/graficos";
import { decimal } from "@/lib/trenes";
import { TrenMedido } from "@/tipos";
import { Globo, Grafico, Muestra } from "./comunes";

export function Evolucion({ trenes }: { trenes: TrenMedido[] }) {
  const dias = useMemo(() => evolucion(trenes), [trenes]);
  const tipos = useMemo(() => tiposDe(trenes), [trenes]);

  return (
    <Grafico
      titulo="Evolución temporal del retraso"
      leyenda={tipos}
      columnas={["Día", ...tipos.map((tipo) => `${tipo} (min)`)]}
      filas={dias.map(({ fecha, retraso }) => [
        fechaCorta(fecha),
        ...tipos.map((tipo) => (tipo in retraso ? decimal(retraso[tipo]) : "—")),
      ])}
    >
      <LineChart data={dias}>
        <CartesianGrid {...REJILLA} />
        <XAxis
          dataKey="fecha"
          {...EJE}
          interval="preserveStartEnd"
          // Con el año, la primera fecha se juntaría con los números del otro eje.
          tickFormatter={(fecha: string) => fechaCorta(fecha).slice(0, 5)}
        />
        <YAxis {...ejeY("Retraso medio (min)")} />
        <Tooltip
          content={({ active, payload }) => {
            const dia = payload?.[0]?.payload as Dia | undefined;
            if (!active || !dia) return null;
            const retrasos = Object.entries(dia.retraso).sort(([, a], [, b]) => b - a);
            return (
              <Globo titulo={fechaCorta(dia.fecha)}>
                {retrasos.map(([tipo, retraso]) => (
                  <p key={tipo} className="flex items-center gap-1.5">
                    <Muestra tipo={tipo} /> {tipo}: {decimal(retraso)} min
                  </p>
                ))}
              </Globo>
            );
          }}
        />
        {tipos.map((tipo) => (
          <Line
            key={tipo}
            type="monotone"
            dataKey={({ retraso }: Dia) => retraso[tipo]}
            stroke={colorServicio(tipo)}
            strokeWidth={1.5}
            // Sin puntos no se vería un día suelto.
            dot={{ r: 1.5, fill: colorServicio(tipo) }}
          />
        ))}
      </LineChart>
    </Grafico>
  );
}
