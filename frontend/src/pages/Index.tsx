import { lazy, Suspense, useState, useMemo, useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { Header } from "@/components/dashboard/Header";
import { FiltersBar } from "@/components/dashboard/FiltersBar";
import { KpiCards } from "@/components/dashboard/KpiCards";
import { RouteScatterChart } from "@/components/dashboard/charts/ScatterChart";
import { ServiceBarChart } from "@/components/dashboard/charts/BarChart";
import { HistogramChart } from "@/components/dashboard/charts/HistogramChart";
import { TemporalLineChart } from "@/components/dashboard/charts/LineChart";
import { Footer } from "@/components/dashboard/Footer";
import { Skeleton } from "@/components/ui/skeleton";
import { useBusqueda, useParadas, useRutas } from "@/hooks/use-train-data";
import { clasificar, computeFields } from "@/lib/train-utils";
import { generatePdfReport } from "@/lib/pdf-report";
import { Filters, Parada, RetrasoTramo, Ruta, Viaje } from "@/types/train";
import { toast } from "sonner";

// Aparte del paquete principal: Leaflet pesa y el resto de la página no lo necesita.
const SeccionMapa = lazy(() => import("@/components/mapa/SeccionMapa"));

const defaultFilters: Filters = {
  numero: null,
  origen: null,
  destino: null,
  fechaDesde: undefined,
  fechaHasta: undefined,
  tipoServicio: null,
};

// Constantes, para no repetir los cálculos en cada render mientras se carga.
const SIN_RUTAS: Ruta[] = [];
const SIN_PARADAS: Parada[] = [];
const SIN_RESULTADO = { trenes: [] as Viaje[], tramos: [] as RetrasoTramo[] };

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
  const [, setParams] = useSearchParams();
  const [pdfLoading, setPdfLoading] = useState(false);

  const { data: rutas = SIN_RUTAS, isLoading: cargandoRutas } = useRutas();
  const { data: paradas = SIN_PARADAS } = useParadas();
  const { data: busqueda = SIN_RESULTADO, dataUpdatedAt, ...estado } = useBusqueda(filters);
  const { trenes, tramos } = busqueda;
  const isLoading = estado.isLoading || cargandoRutas;

  const computed = useMemo(() => {
    const ahora = new Date(dataUpdatedAt);
    const porId = new Map(rutas.map((r) => [r.route_id, r]));
    return trenes.map((v) => computeFields(v, porId.get(v.route_id ?? "") ?? null, ahora));
  }, [trenes, rutas, dataUpdatedAt]);
  const { medidos, cancelados } = useMemo(() => clasificar(computed), [computed]);

  /** Al filtrar se quita el tren elegido: si no, el mapa seguiría enseñando solo ese. */
  const filtrar = useCallback(
    (nuevos: Filters) => {
      setFilters(nuevos);
      setParams({});
    },
    [setParams],
  );

  const handlePdf = useCallback(async () => {
    setPdfLoading(true);
    const toastId = toast.loading("Preparando informe…");
    try {
      await generatePdfReport(filters, medidos, cancelados.length, (status) => {
        toast.loading(status, { id: toastId });
      });
      toast.success("Informe PDF generado", { id: toastId });
    } catch (e) {
      console.error(e);
      toast.error("Error generando el PDF", { id: toastId });
    } finally {
      setPdfLoading(false);
    }
  }, [filters, medidos, cancelados]);

  return (
    <div className="min-h-screen bg-background">
      <Header onGeneratePdf={handlePdf} pdfLoading={pdfLoading} onResetFilters={() => filtrar(defaultFilters)} />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <FiltersBar
        rutas={rutas}
        paradas={paradas}
        filters={filters}
        onFiltersChange={filtrar}
      />
      <div className="h-px bg-border mx-6 md:mx-10" />
      {estado.isError && (
        <p role="alert" className="px-6 md:px-10 py-3 text-sm text-destructive">
          No se han podido cargar los datos. Comprueba la conexión y vuelve a intentarlo.
        </p>
      )}
      <KpiCards data={medidos} cancelados={cancelados.length} isLoading={isLoading} />
      <div className="h-px bg-border mx-6 md:mx-10" />
      <Suspense fallback={<Skeleton className="mx-6 my-5 h-[640px] md:mx-10" />}>
        <SeccionMapa
          filters={filters}
          circulaciones={computed}
          tramos={tramos}
          paradas={paradas}
          isLoading={isLoading}
        />
      </Suspense>
      <div className="h-px bg-border mx-6 md:mx-10" />
      <div data-charts-grid className="grid gap-px bg-border mx-6 md:mx-10 my-0 md:grid-cols-2">
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <RouteScatterChart data={medidos} />}
        </div>
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <ServiceBarChart data={medidos} />}
        </div>
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <HistogramChart data={medidos} />}
        </div>
        <div className="bg-background p-5">
          {isLoading ? <ChartSkeleton /> : <TemporalLineChart data={medidos} />}
        </div>
      </div>
      <Footer />
    </div>
  );
};

export default Index;
