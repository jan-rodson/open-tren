import { useState, useMemo } from "react";
import { Header } from "@/components/dashboard/Header";
import { FiltersBar } from "@/components/dashboard/FiltersBar";
import { KpiCards } from "@/components/dashboard/KpiCards";
import { TrainsTable } from "@/components/dashboard/TrainsTable";
import { RouteScatterChart } from "@/components/dashboard/charts/ScatterChart";
import { ServiceBarChart } from "@/components/dashboard/charts/BarChart";
import { HistogramChart } from "@/components/dashboard/charts/HistogramChart";
import { TemporalLineChart } from "@/components/dashboard/charts/LineChart";
import { useRutas, useCirculaciones } from "@/hooks/use-train-data";
import { computeFields } from "@/lib/train-utils";
import { Filters } from "@/types/train";

const defaultFilters: Filters = {
  origen: null,
  destino: null,
  fechaDesde: undefined,
  fechaHasta: undefined,
  tipoServicio: null,
};

const Index = () => {
  const [filters, setFilters] = useState<Filters>(defaultFilters);
  const [appliedFilters, setAppliedFilters] = useState<Filters>(defaultFilters);

  const { data: rutas = [] } = useRutas();
  const { data: circulaciones = [], isLoading } = useCirculaciones(appliedFilters);

  const computed = useMemo(() => circulaciones.map(computeFields), [circulaciones]);

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <FiltersBar
        rutas={rutas}
        filters={filters}
        onFiltersChange={setFilters}
        onApply={() => setAppliedFilters(filters)}
      />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <KpiCards data={computed} isLoading={isLoading} />
      <div className="grid gap-3 px-6 py-4 md:grid-cols-2 md:px-10">
        <RouteScatterChart data={computed} />
        <ServiceBarChart data={computed} />
        <HistogramChart data={computed} />
        <TemporalLineChart data={computed} />
      </div>
      <TrainsTable data={computed} isLoading={isLoading} />
    </div>
  );
};

export default Index;
