import { ReactElement, ReactNode } from "react";
import { ResponsiveContainer } from "recharts";
import { colorServicio } from "@/lib/colores";

/** Título, gráfico, el color de cada tipo de servicio y los mismos datos en una tabla. */
export function Grafico({
  titulo,
  alto = 280,
  leyenda,
  columnas,
  filas,
  children,
}: {
  titulo: string;
  alto?: number;
  leyenda?: string[];
  columnas: string[];
  filas: (string | number)[][];
  children: ReactElement;
}) {
  return (
    <figure>
      <figcaption className="mb-4 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">{titulo}</figcaption>
      <ResponsiveContainer width="100%" height={alto}>
        {children}
      </ResponsiveContainer>
      {leyenda && (
        <ul className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-muted-foreground">
          {leyenda.map((tipo) => (
            <li key={tipo} className="flex items-center gap-1">
              <Muestra tipo={tipo} />
              {tipo}
            </li>
          ))}
        </ul>
      )}
      {/* Para quien no ve el dibujo o lo lee con un programa. */}
      <details className="texto mt-3 text-xs text-muted-foreground">
        <summary className="cursor-pointer">Ver en una tabla</summary>
        <div className="max-h-80 overflow-y-auto">
          <table>
            <thead>
              <tr>
                {columnas.map((columna) => (
                  <th key={columna}>{columna}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filas.map((fila, i) => (
                <tr key={i}>
                  {fila.map((celda, j) => (
                    <td key={j}>{celda}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}

export function Muestra({ tipo }: { tipo: string }) {
  return <span className="h-2 w-2 rounded" style={{ backgroundColor: colorServicio(tipo) }} />;
}

/** Recuadro con los datos de lo que hay bajo el cursor. */
export function Globo({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <div className="rounded border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-lg">
      <p className="mb-1 font-semibold">{titulo}</p>
      {children}
    </div>
  );
}
