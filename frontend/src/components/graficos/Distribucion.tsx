import { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts";
import { colorServicio } from "@/lib/colores";
import { distribucion, EJE, Intervalo, REJILLA, tiposDe } from "@/lib/graficos";
import { TrenMedido } from "@/tipos";
import { Globo, Grafico, Muestra } from "./comunes";

const minutos = ({ nombre }: Intervalo) => (nombre === "Antes" ? "Antes de su hora" : `${nombre} min`);

const MARCAS = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000];

/** Cuántos trenes hay de cada retraso. La altura es la raíz: si no, los pocos muy retrasados no se verían. */
export function Distribucion({ trenes }: { trenes: TrenMedido[] }) {
  const intervalos = useMemo(() => distribucion(trenes), [trenes]);
  const tipos = useMemo(() => tiposDe(trenes), [trenes]);
  const maximo = Math.max(...intervalos.map(({ total }) => total));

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
        <XAxis dataKey="nombre" {...EJE} interval="preserveStartEnd" angle={-45} textAnchor="end" height={50} label={{ value: "Retraso (min)", position: "insideBottom", offset: 0, fontSize: 10, fill: EJE.stroke }} />
        <YAxis
          {...EJE}
          ticks={MARCAS.filter((marca) => marca <= maximo).map(Math.sqrt)}
          // Sin esto, el eje acaba en la última marca y corta las barras que la pasan.
          domain={[0, "dataMax"]}
          tickFormatter={(raiz: number) => String(Math.round(raiz * raiz))}
          label={{ value: "Nº de trenes (escala √)", angle: -90, position: "insideLeft", offset: 10, fontSize: 10, fill: EJE.stroke, style: { textAnchor: "middle" } }}
        />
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
            // La parte que le toca de la raíz del total.
            dataKey={({ trenes, total }: Intervalo) => (trenes[tipo] ?? 0) / Math.sqrt(total || 1)}
          />
        ))}
      </BarChart>
    </Grafico>
  );
}
