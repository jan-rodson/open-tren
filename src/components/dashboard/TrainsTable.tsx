import { useState, useMemo } from "react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { ChevronUp, ChevronDown } from "lucide-react";
import { CirculacionComputed } from "@/types/train";
import { getDelaySeverity } from "@/lib/train-utils";
import { cn } from "@/lib/utils";

interface TrainsTableProps {
  data: CirculacionComputed[];
  isLoading: boolean;
}

type SortKey = "codigo_tren" | "fecha" | "hora_salida" | "hora_llegada" | "delay_minutos" | "delay_pct_trayecto";

const PAGE_SIZE = 20;

const rowBg: Record<string, string> = {
  ok: "bg-[hsl(142_71%_45%/0.08)]",
  warn: "bg-[hsl(45_93%_47%/0.08)]",
  severe: "bg-[hsl(357_100%_45%/0.08)]",
};

export function TrainsTable({ data, isLoading }: TrainsTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("fecha");
  const [sortAsc, setSortAsc] = useState(false);
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    const copy = [...data];
    copy.sort((a, b) => {
      const av = a[sortKey] ?? "";
      const bv = b[sortKey] ?? "";
      if (typeof av === "number" && typeof bv === "number") return sortAsc ? av - bv : bv - av;
      return sortAsc ? String(av).localeCompare(String(bv)) : String(bv).localeCompare(String(av));
    });
    return copy;
  }, [data, sortKey, sortAsc]);

  const paged = sorted.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  const totalPages = Math.ceil(sorted.length / PAGE_SIZE);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else { setSortKey(key); setSortAsc(true); }
    setPage(0);
  };

  const SortIcon = ({ k }: { k: SortKey }) =>
    sortKey === k ? (sortAsc ? <ChevronUp className="inline h-3 w-3" /> : <ChevronDown className="inline h-3 w-3" />) : null;

  if (isLoading) {
    return (
      <div className="px-8 py-6 md:px-12 space-y-2">
        {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-10 w-full" />)}
      </div>
    );
  }

  if (data.length === 0) {
    return (
      <div className="px-8 py-16 md:px-12 text-center text-muted-foreground">
        No hay datos que coincidan con los filtros seleccionados.
      </div>
    );
  }

  return (
    <div className="px-8 py-6 md:px-12">
      <div className="rounded-lg border border-border overflow-auto">
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="cursor-pointer" onClick={() => toggleSort("codigo_tren")}>Código tren <SortIcon k="codigo_tren" /></TableHead>
              <TableHead>Origen</TableHead>
              <TableHead>Destino</TableHead>
              <TableHead>Tipo servicio</TableHead>
              <TableHead className="cursor-pointer" onClick={() => toggleSort("fecha")}>Fecha <SortIcon k="fecha" /></TableHead>
              <TableHead className="cursor-pointer" onClick={() => toggleSort("hora_salida")}>Hora salida <SortIcon k="hora_salida" /></TableHead>
              <TableHead className="cursor-pointer" onClick={() => toggleSort("hora_llegada")}>Hora llegada <SortIcon k="hora_llegada" /></TableHead>
              <TableHead className="cursor-pointer text-right" onClick={() => toggleSort("delay_minutos")}>Retraso (min) <SortIcon k="delay_minutos" /></TableHead>
              <TableHead className="cursor-pointer text-right" onClick={() => toggleSort("delay_pct_trayecto")}>% trayecto <SortIcon k="delay_pct_trayecto" /></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {paged.map((c) => {
              const severity = getDelaySeverity(c.delay_minutos);
              return (
                <TableRow key={c.trip_id} className={cn("border-border", rowBg[severity])}>
                  <TableCell className="font-mono text-sm">{c.codigo_tren}</TableCell>
                  <TableCell>{c.rutas?.origen_nombre}</TableCell>
                  <TableCell>{c.rutas?.destino_nombre}</TableCell>
                  <TableCell>{c.rutas?.tipo_servicio}</TableCell>
                  <TableCell>{c.fecha}</TableCell>
                  <TableCell>{c.hora_salida?.slice(0, 5)}</TableCell>
                  <TableCell>{c.hora_llegada?.slice(0, 5)}</TableCell>
                  <TableCell className="text-right font-mono">{c.delay_minutos}</TableCell>
                  <TableCell className="text-right font-mono">{c.delay_pct_trayecto}%</TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
      {totalPages > 1 && (
        <div className="mt-3 flex items-center justify-between">
          <p className="text-xs text-muted-foreground">
            Página {page + 1} de {totalPages} · {sorted.length} registros
          </p>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => setPage(Math.max(0, page - 1))} disabled={page === 0}>
              Anterior
            </Button>
            <Button variant="outline" size="sm" onClick={() => setPage(Math.min(totalPages - 1, page + 1))} disabled={page >= totalPages - 1}>
              Siguiente
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
