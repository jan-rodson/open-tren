import { useMemo } from "react";
import { format } from "date-fns";
import { es } from "date-fns/locale";
import { CalendarIcon } from "lucide-react";
import { DateRange } from "react-day-picker";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Calendar } from "@/components/ui/calendar";
import { cn } from "@/lib/utils";
import { Filters, Ruta } from "@/types/train";

interface FiltersBarProps {
  rutas: Ruta[];
  filters: Filters;
  onFiltersChange: (f: Filters) => void;
  onApply: () => void;
}

export function FiltersBar({ rutas, filters, onFiltersChange, onApply }: FiltersBarProps) {
  const origenes = useMemo(
    () => [...new Set(rutas.map((r) => r.origen_nombre).filter(Boolean))] as string[],
    [rutas]
  );

  const destinos = useMemo(() => {
    const filtered = filters.origen
      ? rutas.filter((r) => r.origen_nombre === filters.origen)
      : rutas;
    return [...new Set(filtered.map((r) => r.destino_nombre).filter(Boolean))] as string[];
  }, [rutas, filters.origen]);

  const tiposServicio = useMemo(
    () => [...new Set(rutas.map((r) => r.tipo_servicio).filter(Boolean))] as string[],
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
    if (!dateRange?.from) return "Seleccionar periodo";
    if (!dateRange.to) return format(dateRange.from, "dd MMM yyyy", { locale: es });
    return `${format(dateRange.from, "dd MMM", { locale: es })} – ${format(dateRange.to, "dd MMM yyyy", { locale: es })}`;
  };

  return (
    <div className="flex flex-wrap items-end gap-3 px-6 py-4 md:px-10">
      <FilterSelect
        label="Origen"
        value={filters.origen ?? "all"}
        onChange={(v) => update({ origen: v === "all" ? null : v, destino: null })}
        options={origenes}
      />
      <FilterSelect
        label="Destino"
        value={filters.destino ?? "all"}
        onChange={(v) => update({ destino: v === "all" ? null : v })}
        options={destinos}
      />

      <div className="space-y-1.5">
        <label className="text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">Periodo</label>
        <Popover>
          <PopoverTrigger asChild>
            <Button
              variant="outline"
              className={cn(
                "w-[240px] justify-start bg-card text-left text-sm font-normal",
                !dateRange?.from && "text-muted-foreground"
              )}
            >
              <CalendarIcon className="mr-2 h-3.5 w-3.5" />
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
      </div>

      <FilterSelect
        label="Tipo servicio"
        value={filters.tipoServicio ?? "all"}
        onChange={(v) => update({ tipoServicio: v === "all" ? null : v })}
        options={tiposServicio}
        width="w-[140px]"
      />

      <Button onClick={onApply} size="sm" className="bg-primary text-primary-foreground hover:bg-primary/90 text-xs font-semibold uppercase tracking-wider">
        Aplicar
      </Button>
    </div>
  );
}

function FilterSelect({
  label, value, onChange, options, width = "w-[160px]"
}: { label: string; value: string; onChange: (v: string) => void; options: string[]; width?: string }) {
  return (
    <div className="space-y-1.5">
      <label className="text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">{label}</label>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger className={cn(width, "bg-card text-sm")}>
          <SelectValue placeholder="Todos" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="all">Todos</SelectItem>
          {options.map((o) => (
            <SelectItem key={o} value={o}>{o}</SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
