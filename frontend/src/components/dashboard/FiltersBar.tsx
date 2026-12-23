import { useEffect, useMemo, useState } from "react";
import { CalendarIcon } from "lucide-react";
import { DateRange } from "react-day-picker";
import { SelectorParada } from "@/components/dashboard/SelectorParada";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Calendar } from "@/components/ui/calendar";
import { Input } from "@/components/ui/input";
import { useDestinos } from "@/hooks/use-train-data";
import { limpiarNumero } from "@/lib/busqueda";
import { textoPeriodo } from "@/lib/fechas";
import { cn } from "@/lib/utils";
import { Filters, Parada, Ruta } from "@/types/train";

interface FiltersBarProps {
  rutas: Ruta[];
  paradas: Parada[];
  filters: Filters;
  onFiltersChange: (f: Filters) => void;
}

export function FiltersBar({ rutas, paradas, filters, onFiltersChange }: FiltersBarProps) {
  const { data: destinos } = useDestinos(filters);
  const alcanzables = useMemo(
    () => (destinos ? paradas.filter((p) => destinos.has(p.parada_id)) : paradas),
    [paradas, destinos],
  );

  const tiposServicio = useMemo(() => {
    const ordenados = rutas
      .map((r) => r.tipo_servicio)
      .filter((tipo): tipo is string => Boolean(tipo))
      .sort((a, b) => a.localeCompare(b, "es"));
    // Renfe escribe el mismo tipo de varias formas: «Regional» y «REGIONAL».
    return ordenados.filter((tipo, i) => tipo.toUpperCase() !== ordenados[i - 1]?.toUpperCase());
  }, [rutas]);

  const update = (partial: Partial<Filters>) =>
    onFiltersChange({ ...filters, ...partial });

  const dateRange: DateRange | undefined =
    filters.fechaDesde || filters.fechaHasta
      ? { from: filters.fechaDesde, to: filters.fechaHasta }
      : undefined;

  const handleDateRangeChange = (range: DateRange | undefined) => {
    update({ fechaDesde: range?.from, fechaHasta: range?.to });
  };

  return (
    <div className="grid grid-cols-2 gap-2 px-6 py-3 md:px-10 md:grid-cols-5">
      <CampoNumero valor={filters.numero} onCambio={(numero) => update({ numero })} />
      <SelectorParada
        etiqueta="Origen"
        valor={filters.origen}
        paradas={paradas}
        onCambio={(origen) => update({ origen })}
      />
      <SelectorParada
        etiqueta="Destino"
        valor={filters.destino}
        paradas={alcanzables}
        onCambio={(destino) => update({ destino })}
      />

      <Popover>
        <PopoverTrigger asChild>
          <Button
            variant="outline"
            size="sm"
            className={cn(
              "h-8 justify-start text-[11px] font-normal border-border bg-transparent uppercase tracking-[0.05em]",
              !dateRange?.from && "text-muted-foreground"
            )}
          >
            <CalendarIcon className="mr-1.5 h-3 w-3" />
            {textoPeriodo(filters)}
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-auto p-0" align="start">
          <Calendar
            mode="range"
            selected={dateRange}
            onSelect={handleDateRangeChange}
            // El primer clic deja el periodo abierto: «Desde…».
            resetOnSelect
            numberOfMonths={2}
            className="p-3 pointer-events-auto"
          />
        </PopoverContent>
      </Popover>

      <FilterSelect
        value={filters.tipoServicio ?? "all"}
        onChange={(v) => update({ tipoServicio: v === "all" ? null : v })}
        options={tiposServicio}
        placeholder="Tipo de servicio"
      />
    </div>
  );
}

/** Espera antes de buscar el número que se está escribiendo. */
const ESPERA_MS = 500;

function CampoNumero({ valor, onCambio }: { valor: string | null; onCambio: (numero: string | null) => void }) {
  const [texto, setTexto] = useState(valor ?? "");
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
    <Input
      type="search"
      inputMode="numeric"
      aria-label="Número de tren"
      placeholder="Nº de tren"
      value={texto}
      onChange={(e) => setTexto(limpiarNumero(e.target.value))}
      className="col-span-2 h-8 border-border bg-transparent px-3 text-[11px] uppercase tracking-[0.05em] md:col-span-1 md:text-[11px]"
    />
  );
}

function FilterSelect({
  value, onChange, options, placeholder
}: { value: string; onChange: (v: string) => void; options: string[]; placeholder: string }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger
        aria-label={placeholder}
        className="h-8 w-full bg-transparent text-[11px] uppercase tracking-[0.05em] border-border">
        <SelectValue placeholder={placeholder} />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="all">{placeholder}</SelectItem>
        {options.map((o) => (
          <SelectItem key={o} value={o}>{o}</SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
