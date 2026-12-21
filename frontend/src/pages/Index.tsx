import { useState, useMemo, useCallback } from "react";
import { Header } from "@/components/dashboard/Header";
import { FiltersBar } from "@/components/dashboard/FiltersBar";
import { KpiCards } from "@/components/dashboard/KpiCards";
import { TrainsTable } from "@/components/dashboard/TrainsTable";
import { RouteScatterChart } from "@/components/dashboard/charts/ScatterChart";
import { ServiceBarChart } from "@/components/dashboard/charts/BarChart";
import { HistogramChart } from "@/components/dashboard/charts/HistogramChart";
import { TemporalLineChart } from "@/components/dashboard/charts/LineChart";
import { AiChat } from "@/components/dashboard/AiChat";
import { Footer } from "@/components/dashboard/Footer";
import { Skeleton } from "@/components/ui/skeleton";
import { useRutas, useCirculaciones } from "@/hooks/use-train-data";
import { computeFields } from "@/lib/train-utils";
import { generatePdfReport } from "@/lib/pdf-report";
import { Filters } from "@/types/train";
import { toast } from "sonner";

const defaultFilters: Filters = {
  origen: null,
  destino: null,
  fechaDesde: undefined,
  fechaHasta: undefined,
  tipoServicio: null,
};

function ChartSkeleton() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-3 w-40" />
      <Skeleton className="h-[280px] w-full" />
    </div>
  );
}

const Index = () => {
  const [filters, setFilters] = useState<Filters>(defaultFilters);
  const [pdfLoading, setPdfLoading] = useState(false);

  const { data: rutas = [] } = useRutas();
  const { data: circulaciones = [], isLoading } = useCirculaciones(filters);

  const computed = useMemo(() => circulaciones.map(computeFields), [circulaciones]);

  const handlePdf = useCallback(async () => {
    setPdfLoading(true);
    const toastId = toast.loading("Preparando informe…");
    try {
      await generatePdfReport(filters, computed, (status) => {
        toast.loading(status, { id: toastId });
      });
      toast.success("Informe PDF generado", { id: toastId });
    } catch (e) {
      console.error(e);
      toast.error("Error generando el PDF", { id: toastId });
    } finally {
      setPdfLoading(false);
    }
  }, [filters, computed]);

  return (
    <div className="min-h-screen bg-background">
      <Header onGeneratePdf={handlePdf} pdfLoading={pdfLoading} onResetFilters={() => setFilters(defaultFilters)} />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <FiltersBar
        rutas={rutas}
        filters={filters}
        onFiltersChange={setFilters}
      />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <KpiCards data={computed} isLoading={isLoading} />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <div data-charts-grid className="grid gap-px bg-border mx-6 md:mx-10 my-0 md:grid-cols-2">
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <RouteScatterChart data={computed} />}
        </div>
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <ServiceBarChart data={computed} />}
        </div>
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <HistogramChart data={computed} />}
        </div>
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <TemporalLineChart data={computed} />}
        </div>
      </div>
      <div className="h-px bg-border mx-6 md:mx-10" />
      <TrainsTable data={computed} isLoading={isLoading} />
      <Footer />
      <AiChat filters={filters} data={computed} />
    </div>
  );
};

export default Index;
