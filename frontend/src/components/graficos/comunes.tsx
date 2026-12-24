import { ReactElement, ReactNode } from "react";
import { ResponsiveContainer } from "recharts";
import { colorServicio } from "@/lib/colores";

/** Título, gráfico y, debajo, el color de cada tipo de servicio. */
export function Grafico({
  titulo,
  alto = 280,
  leyenda = [],
  children,
}: {
  titulo: string;
  alto?: number;
  leyenda?: string[];
  children: ReactElement;
}) {
  return (
    <figure>
      <figcaption className="mb-4 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">{titulo}</figcaption>
      <ResponsiveContainer width="100%" height={alto}>
        {children}
      </ResponsiveContainer>
      <ul className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[10px] text-muted-foreground">
        {leyenda.map((tipo) => (
          <li key={tipo} className="flex items-center gap-1">
            <Muestra tipo={tipo} />
            {tipo}
          </li>
        ))}
      </ul>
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
