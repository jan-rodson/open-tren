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

  const { data: rutas = [] } = useRutas();
  const { data: circulaciones = [], isLoading } = useCirculaciones(filters);

  const computed = useMemo(() => circulaciones.map(computeFields), [circulaciones]);

  return (
    <div className="min-h-screen bg-background">
      <Header />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <FiltersBar
        rutas={rutas}
        filters={filters}
        onFiltersChange={setFilters}
      />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <KpiCards data={computed} isLoading={isLoading} />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <div className="grid gap-px bg-border mx-6 md:mx-10 my-0 md:grid-cols-2">
        <div className="bg-background p-5">
          <RouteScatterChart data={computed} />
        </div>
        <div className="bg-background p-5">
          <ServiceBarChart data={computed} />
        </div>
        <div className="bg-background p-5">
          <HistogramChart data={computed} />
        </div>
        <div className="bg-background p-5">
          <TemporalLineChart data={computed} />
        </div>
      </div>
      <div className="h-px bg-border mx-6 md:mx-10" />
      <TrainsTable data={computed} isLoading={isLoading} />
    </div>
  );
};

export default Index;
