import { useMemo } from "react";
import { format } from "date-fns";
import { CalendarIcon } from "lucide-react";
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

  return (
    <div className="flex flex-wrap items-end gap-3 border-b border-border px-6 py-4">
      <div className="space-y-1">
        <label className="text-xs text-muted-foreground">Origen</label>
        <Select
          value={filters.origen ?? "all"}
          onValueChange={(v) => update({ origen: v === "all" ? null : v, destino: null })}
        >
          <SelectTrigger className="w-[180px] bg-card">
            <SelectValue placeholder="Todos" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos</SelectItem>
            {origenes.map((o) => (
              <SelectItem key={o} value={o}>{o}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="space-y-1">
        <label className="text-xs text-muted-foreground">Destino</label>
        <Select
          value={filters.destino ?? "all"}
          onValueChange={(v) => update({ destino: v === "all" ? null : v })}
        >
          <SelectTrigger className="w-[180px] bg-card">
            <SelectValue placeholder="Todos" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos</SelectItem>
            {destinos.map((d) => (
              <SelectItem key={d} value={d}>{d}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="space-y-1">
        <label className="text-xs text-muted-foreground">Fecha desde</label>
        <Popover>
          <PopoverTrigger asChild>
            <Button variant="outline" className={cn("w-[160px] justify-start bg-card text-left font-normal", !filters.fechaDesde && "text-muted-foreground")}>
              <CalendarIcon className="mr-2 h-4 w-4" />
              {filters.fechaDesde ? format(filters.fechaDesde, "dd/MM/yyyy") : "Seleccionar"}
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-auto p-0" align="start">
            <Calendar mode="single" selected={filters.fechaDesde} onSelect={(d) => update({ fechaDesde: d ?? undefined })} className="p-3 pointer-events-auto" />
          </PopoverContent>
        </Popover>
      </div>

      <div className="space-y-1">
        <label className="text-xs text-muted-foreground">Fecha hasta</label>
        <Popover>
          <PopoverTrigger asChild>
            <Button variant="outline" className={cn("w-[160px] justify-start bg-card text-left font-normal", !filters.fechaHasta && "text-muted-foreground")}>
              <CalendarIcon className="mr-2 h-4 w-4" />
              {filters.fechaHasta ? format(filters.fechaHasta, "dd/MM/yyyy") : "Seleccionar"}
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-auto p-0" align="start">
            <Calendar mode="single" selected={filters.fechaHasta} onSelect={(d) => update({ fechaHasta: d ?? undefined })} className="p-3 pointer-events-auto" />
          </PopoverContent>
        </Popover>
      </div>

      <div className="space-y-1">
        <label className="text-xs text-muted-foreground">Tipo de servicio</label>
        <Select
          value={filters.tipoServicio ?? "all"}
          onValueChange={(v) => update({ tipoServicio: v === "all" ? null : v })}
        >
          <SelectTrigger className="w-[160px] bg-card">
            <SelectValue placeholder="Todos" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos</SelectItem>
            {tiposServicio.map((t) => (
              <SelectItem key={t} value={t}>{t}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <Button onClick={onApply} className="bg-primary text-primary-foreground hover:bg-primary/90">
        Aplicar filtros
      </Button>
    </div>
  );
}
