import { useEffect, useMemo, useState } from "react";
import { clsx } from "clsx";
import { subMonths } from "date-fns";
import { CalendarIcon } from "lucide-react";
import { Calendar } from "@/components/ui/calendar";
import { BOTON, FOCO } from "@/components/ui/clases";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useDestinos } from "@/hooks/use-trenes";
import { limpiarNumero } from "@/lib/busqueda";
import { textoPeriodo } from "@/lib/fechas";
import { Filtros, Parada, Ruta } from "@/tipos";
import { SelectorParada } from "./SelectorParada";

/** Aspecto común de los cinco filtros. En el móvil no caben con las letras separadas. */
const CAMPO = "h-8 w-full rounded-md border bg-transparent px-3 text-xs uppercase sm:tracking-[0.05em]";
const CUALQUIERA = "cualquiera";

interface BarraFiltrosProps {
  rutas: Map<string, Ruta>;
  paradas: Parada[];
  filtros: Filtros;
  onCambio: (filtros: Filtros) => void;
}

export function BarraFiltros({ rutas, paradas, filtros, onCambio }: BarraFiltrosProps) {
  const { data: destinos } = useDestinos(filtros);
  const alcanzables = useMemo(
    () => (destinos ? paradas.filter((p) => destinos.has(p.parada_id)) : paradas),
    [paradas, destinos],
  );
  const tipos = useMemo(() => [...new Set(Array.from(rutas.values(), (r) => r.tipo_servicio))].sort(), [rutas]);
  const cambiar = (cambios: Partial<Filtros>) => onCambio({ ...filtros, ...cambios });

  return (
    <div className="grid grid-cols-2 gap-2 px-6 py-3 md:px-10 lg:grid-cols-5">
      <CampoNumero valor={filtros.numero} onCambio={(numero) => cambiar({ numero })} />
      <SelectorParada
        etiqueta="Origen"
        valor={filtros.origen}
        paradas={paradas}
        onCambio={(origen) => cambiar({ origen })}
        className={CAMPO}
      />
      <SelectorParada
        etiqueta="Destino"
        valor={filtros.destino}
        paradas={alcanzables}
        onCambio={(destino) => cambiar({ destino })}
        className={CAMPO}
      />

      <Popover>
        <PopoverTrigger className={clsx(BOTON, CAMPO, "gap-1.5", !filtros.fechaDesde && "text-muted-foreground")}>
          <CalendarIcon className="h-3 w-3" />
          <span className="flex-1 truncate text-left">{textoPeriodo(filtros)}</span>
        </PopoverTrigger>
        <PopoverContent>
          <Calendar
            mode="range"
            selected={{ from: filtros.fechaDesde, to: filtros.fechaHasta }}
            onSelect={(rango) => cambiar({ fechaDesde: rango?.from, fechaHasta: rango?.to })}
            // El primer clic deja el periodo abierto: «Desde…».
            resetOnSelect
            // El mes pasado y este: en el que viene aún no hay retrasos.
            defaultMonth={subMonths(new Date(), 1)}
            numberOfMonths={2}
          />
        </PopoverContent>
      </Popover>

      <Select
        value={filtros.tipoServicio ?? CUALQUIERA}
        onValueChange={(tipo) => cambiar({ tipoServicio: tipo === CUALQUIERA ? null : tipo })}
      >
        <SelectTrigger
          aria-label="Tipo de servicio"
          className={clsx(CAMPO, !filtros.tipoServicio && "text-muted-foreground")}
        >
          <SelectValue>{filtros.tipoServicio ?? "Tipo de servicio"}</SelectValue>
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={CUALQUIERA}>Tipo de servicio</SelectItem>
          {tipos.map((tipo) => (
            <SelectItem key={tipo} value={tipo}>
              {tipo}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

/** Espera antes de buscar el número que se está escribiendo. */
const ESPERA_MS = 500;

function CampoNumero({ valor, onCambio }: { valor: string | null; onCambio: (numero: string | null) => void }) {
  const [texto, setTexto] = useState(valor ?? "");
  // Si cambia desde fuera, como al quitar los filtros, se copia lo nuevo.
  const [anterior, setAnterior] = useState(valor);
  if (valor !== anterior) {
    setAnterior(valor);
    setTexto(valor ?? "");
  }
  useEffect(() => {
    if (texto === (valor ?? "")) return;
    const espera = setTimeout(() => onCambio(texto || null), ESPERA_MS);
    return () => clearTimeout(espera);
  }, [texto, valor, onCambio]);

  return (
    <input
      type="search"
      inputMode="numeric"
      aria-label="Número de tren"
      placeholder="Nº de tren"
      value={texto}
      onChange={(e) => setTexto(limpiarNumero(e.target.value))}
      className={clsx(CAMPO, FOCO, "col-span-2 placeholder:text-muted-foreground lg:col-span-1")}
    />
  );
}
