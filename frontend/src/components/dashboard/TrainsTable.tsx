import { useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { ChevronUp, ChevronDown, ChevronsLeft, ChevronsRight } from "lucide-react";
import { CirculacionComputed } from "@/types/train";
import { enlaceMapa, getDelaySeverity } from "@/lib/train-utils";
import { cn } from "@/lib/utils";

interface TrainsTableProps {
  data: CirculacionComputed[];
  isLoading: boolean;
}

type SortKey = "codigo_tren" | "fecha" | "hora_salida" | "hora_llegada" | "delay_minutos" | "delay_pct_trayecto";

const PAGE_SIZE = 20;

export function TrainsTable({ data, isLoading }: TrainsTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("fecha");
  const [sortAsc, setSortAsc] = useState(false);
  const [paginaElegida, setPage] = useState(0);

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

  const totalPages = Math.ceil(sorted.length / PAGE_SIZE);
  // Al filtrar puede haber menos páginas que antes: nunca se pasa de la última.
  const page = Math.min(paginaElegida, Math.max(0, totalPages - 1));
  const paged = sorted.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else { setSortKey(key); setSortAsc(true); }
    setPage(0);
  };

  const SortIcon = ({ k }: { k: SortKey }) =>
    sortKey === k ? (sortAsc ? <ChevronUp className="inline h-3 w-3 ml-0.5" /> : <ChevronDown className="inline h-3 w-3 ml-0.5" />) : null;

  if (isLoading) {
    return (
      <div className="px-6 py-6 md:px-10 space-y-2">
        {Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-8 w-full" />)}
      </div>
    );
  }

  if (data.length === 0) {
    return (
      <div className="px-6 py-16 md:px-10 text-center text-sm text-muted-foreground">
        No hay datos que coincidan con los filtros seleccionados.
      </div>
    );
  }

  return (
    <div className="px-6 py-5 md:px-10">
      <p className="mb-3 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">Detalle de circulaciones</p>
      <div className="overflow-auto">
        <Table>
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="cursor-pointer text-xs font-medium text-muted-foreground" onClick={() => toggleSort("codigo_tren")}>Código<SortIcon k="codigo_tren" /></TableHead>
              <TableHead className="text-xs font-medium text-muted-foreground">Origen</TableHead>
              <TableHead className="text-xs font-medium text-muted-foreground">Destino</TableHead>
              <TableHead className="text-xs font-medium text-muted-foreground">Tipo</TableHead>
              <TableHead className="cursor-pointer text-xs font-medium text-muted-foreground" onClick={() => toggleSort("fecha")}>Fecha<SortIcon k="fecha" /></TableHead>
              <TableHead className="cursor-pointer text-xs font-medium text-muted-foreground" onClick={() => toggleSort("hora_salida")}>Salida<SortIcon k="hora_salida" /></TableHead>
              <TableHead className="cursor-pointer text-xs font-medium text-muted-foreground" onClick={() => toggleSort("hora_llegada")}>Llegada<SortIcon k="hora_llegada" /></TableHead>
              <TableHead className="cursor-pointer text-xs font-medium text-muted-foreground text-right" onClick={() => toggleSort("delay_minutos")}>Retraso (min)<SortIcon k="delay_minutos" /></TableHead>
              <TableHead className="cursor-pointer text-xs font-medium text-muted-foreground text-right" onClick={() => toggleSort("delay_pct_trayecto")}>% tray.<SortIcon k="delay_pct_trayecto" /></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {paged.map((c, idx) => {
              // Sin salir y sin retraso anunciado aún no se sabe si será puntual.
              const estado = c.cancelado
                ? "Cancelado"
                : !c.ha_salido && c.delay_minutos === 0
                ? "Programado"
                : null;
              const severity = getDelaySeverity(c.delay_minutos);
              const dotColor = severity === "ok"
                ? "bg-delay-ok"
                : severity === "warn"
                ? "bg-delay-warn"
                : "bg-delay-severe";
              return (
                <TableRow key={`${c.codigo_tren}-${c.fecha}`} className={cn("border-border hover:bg-muted/50", idx % 2 === 1 && "bg-muted/30")}>
                  <TableCell className="font-mono text-xs">
                    {c.codigo_tren && c.fecha ? (
                      <Link
                        to={enlaceMapa({ codigo_tren: c.codigo_tren, fecha: c.fecha })}
                        className="underline decoration-border underline-offset-4 hover:decoration-foreground"
                        title="Ver el recorrido en el mapa"
                      >
                        {c.codigo_tren}
                      </Link>
                    ) : (
                      c.codigo_tren
                    )}
                  </TableCell>
                  <TableCell className="text-xs">{c.rutas?.origen_nombre}</TableCell>
                  <TableCell className="text-xs">{c.rutas?.destino_nombre}</TableCell>
                  <TableCell className="text-xs text-muted-foreground">{c.rutas?.tipo_servicio}</TableCell>
                  <TableCell className="text-xs">{c.fecha ? c.fecha.split("-").reverse().join("-") : "-"}</TableCell>
                  <TableCell className="text-xs">{c.hora_salida?.slice(0, 5)}</TableCell>
                  <TableCell className="text-xs">{c.hora_llegada?.slice(0, 5)}</TableCell>
                  <TableCell className="text-right text-xs">
                    {estado ? (
                      <span className={c.cancelado ? "text-destructive" : "text-muted-foreground"}>{estado}</span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5">
                        <span className={cn("h-1.5 w-1.5 rounded-full", dotColor)} />
                        {c.delay_minutos}
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="text-right font-mono text-xs text-muted-foreground">{estado ? "–" : `${c.delay_pct_trayecto}%`}</TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </div>
      {totalPages > 1 && (
        <div className="mt-4 flex items-center justify-between">
          <p className="text-xs text-muted-foreground">
            {page + 1} / {totalPages} · {sorted.length} registros
          </p>
          <div className="flex gap-1">
            <Button variant="ghost" size="sm" className="h-7 w-7 p-0" onClick={() => setPage(0)} disabled={page === 0} aria-label="Primera página">
              <ChevronsLeft className="h-3.5 w-3.5" />
            </Button>
            <Button variant="ghost" size="sm" className="h-7 text-xs" onClick={() => setPage(Math.max(0, page - 1))} disabled={page === 0}>
              Anterior
            </Button>
            <Button variant="ghost" size="sm" className="h-7 text-xs" onClick={() => setPage(Math.min(totalPages - 1, page + 1))} disabled={page >= totalPages - 1}>
              Siguiente
            </Button>
            <Button variant="ghost" size="sm" className="h-7 w-7 p-0" onClick={() => setPage(totalPages - 1)} disabled={page >= totalPages - 1} aria-label="Última página">
              <ChevronsRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
