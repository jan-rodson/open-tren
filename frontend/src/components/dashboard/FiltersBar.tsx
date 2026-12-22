import { useMemo } from "react";
import { format } from "date-fns";
import { es } from "date-fns/locale";
import { CalendarIcon } from "lucide-react";
import { DateRange } from "react-day-picker";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Calendar } from "@/components/ui/calendar";
import { DIAS_POR_DEFECTO } from "@/lib/fechas";
import { cn } from "@/lib/utils";
import { Filters, Ruta } from "@/types/train";

interface FiltersBarProps {
  rutas: Ruta[];
  filters: Filters;
  onFiltersChange: (f: Filters) => void;
}

export function FiltersBar({ rutas, filters, onFiltersChange }: FiltersBarProps) {
  const origenes = useMemo(
    () => ([...new Set(rutas.map((r) => r.origen_nombre).filter(Boolean))] as string[]).sort((a, b) => a.localeCompare(b, "es")),
    [rutas]
  );

  const destinos = useMemo(() => {
    const filtered = filters.origen
      ? rutas.filter((r) => r.origen_nombre === filters.origen)
      : rutas;
    return ([...new Set(filtered.map((r) => r.destino_nombre).filter(Boolean))] as string[]).sort((a, b) => a.localeCompare(b, "es"));
  }, [rutas, filters.origen]);

  const tiposServicio = useMemo(
    () => ([...new Set(rutas.map((r) => r.tipo_servicio).filter(Boolean))] as string[]).sort((a, b) => a.localeCompare(b, "es")),
    [rutas]
  );

  const update = (partial: Partial<Filters>) =>
    onFiltersChange({ ...filters, ...partial });

  const dateRange: DateRange | undefined =
    filters.fechaDesde || filters.fechaHasta
      ? { from: filters.fechaDesde, to: filters.fechaHasta }
      : undefined;

  const handleDateRangeChange = (range: DateRange | undefined) => {
    update({ fechaDesde: range?.from, fechaHasta: range?.to });
  };

  const formatDateRange = () => {
    if (!dateRange?.from) return `Últimos ${DIAS_POR_DEFECTO} días`;
    if (!dateRange.to) return format(dateRange.from, "dd MMM yyyy", { locale: es });
    return `${format(dateRange.from, "dd MMM", { locale: es })} – ${format(dateRange.to, "dd MMM yyyy", { locale: es })}`;
  };

  return (
    <div className="grid grid-cols-2 gap-2 px-6 py-3 md:px-10 md:grid-cols-4">
      <FilterSelect
        value={filters.origen ?? "all"}
        onChange={(v) => update({ origen: v === "all" ? null : v, destino: null })}
        options={origenes}
        placeholder="Origen"
      />
      <FilterSelect
        value={filters.destino ?? "all"}
        onChange={(v) => update({ destino: v === "all" ? null : v })}
        options={destinos}
        placeholder="Destino"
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
            {formatDateRange()}
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-auto p-0" align="start">
          <Calendar
            mode="range"
            selected={dateRange}
            onSelect={handleDateRangeChange}
            numberOfMonths={2}
            className="p-3 pointer-events-auto"
          />
        </PopoverContent>
      </Popover>

      <FilterSelect
        value={filters.tipoServicio ?? "all"}
        onChange={(v) => update({ tipoServicio: v === "all" ? null : v })}
        options={tiposServicio}
        placeholder="Tipo servicio"
      />
    </div>
  );
}

function FilterSelect({
  value, onChange, options, placeholder
}: { value: string; onChange: (v: string) => void; options: string[]; placeholder: string }) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger className="h-8 w-full bg-transparent text-[11px] uppercase tracking-[0.05em] border-border">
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
