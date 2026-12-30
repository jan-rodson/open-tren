import { lazy, ReactNode, Suspense, useMemo } from "react";
import { BarraFiltros } from "@/components/BarraFiltros";
import { Cabecera } from "@/components/Cabecera";
import { Indicadores } from "@/components/Indicadores";
import { Skeleton } from "@/components/ui/skeleton";
import { filtrar, useFiltros } from "@/hooks/use-direccion";
import { useBusqueda, useParadas, useRutas } from "@/hooks/use-trenes";
import { rangoConsulta } from "@/lib/fechas";
import { clasificar, completar } from "@/lib/trenes";
import { Filtros, Parada, RetrasoTramo, Ruta, Viaje } from "@/tipos";

// Aparte: el mapa y los gráficos pesan más que el resto, que así se ve antes. Si uno no se descarga, lo
// dice en su sitio: sin el `catch`, la página entera se quedaría en blanco.
const SeccionMapa = lazy(() => import("@/components/mapa/SeccionMapa").catch(sinDescargar));
const Graficos = lazy(() => import("@/components/graficos/Graficos").catch(sinDescargar));

const SIN_FILTROS: Filtros = {
  numero: null,
  origen: null,
  destino: null,
  fechaDesde: undefined,
  fechaHasta: undefined,
  tipoServicio: null,
};

// Constantes, para no repetir los cálculos en cada render mientras se carga.
const SIN_RUTAS = new Map<string, Ruta>();
const SIN_PARADAS: Parada[] = [];
const SIN_RESULTADO = { trenes: [] as Viaje[], tramos: [] as RetrasoTramo[] };

const HUECO = <Skeleton className="mx-6 my-5 h-[640px] md:mx-10" />;

/** La página: filtros, indicadores, mapa y gráficos de los mismos trenes. */
export default function App() {
  const rutas = useRutas();
  const { data: paradas = SIN_PARADAS } = useParadas();
  const filtros = useFiltros(paradas);
  const { data: { trenes, tramos } = SIN_RESULTADO, dataUpdatedAt, ...busqueda } = useBusqueda(filtros);
  const cargando = busqueda.isLoading || rutas.isLoading;
  const porId = rutas.data ?? SIN_RUTAS;

  const completos = useMemo(() => {
    const ahora = new Date(dataUpdatedAt);
    return trenes.map((viaje) => completar(viaje, porId.get(viaje.route_id) ?? null, ahora));
  }, [trenes, porId, dataUpdatedAt]);
  const { medidos, cancelados } = useMemo(() => clasificar(completos), [completos]);
  const { hasta } = rangoConsulta(filtros);

  return (
    <>
      <Cabecera onQuitarFiltros={() => filtrar(SIN_FILTROS)} />
      <main>
        <Raya />
        <BarraFiltros rutas={porId} paradas={paradas} filtros={filtros} onCambio={filtrar} />
        <Raya />
        {hasta >= "2026-12-29" && (
          <p className="px-6 pt-3 text-sm text-muted-foreground md:px-10">
            Renfe dejó de incluir el retraso en estos datos abiertos el 29 de diciembre de 2026.
            Ese día tiene datos parciales. Los horarios, las posiciones y las cancelaciones siguen disponibles.{" "}
            <a className="enlace" href="/metodologia">Metodología y fuentes</a>
          </p>
        )}
        {(busqueda.isError || rutas.isError) && (
          <Aviso>No se han podido cargar los datos. Comprueba la conexión y vuelve a intentarlo.</Aviso>
        )}
        <Indicadores trenes={medidos} cancelados={cancelados.length} cargando={cargando} />
        <Raya />
        <Suspense fallback={HUECO}>
          <SeccionMapa filtros={filtros} trenes={completos} tramos={tramos} paradas={paradas} cargando={cargando} />
        </Suspense>
        <Raya />
        <Suspense fallback={HUECO}>{cargando ? HUECO : <Graficos trenes={medidos} />}</Suspense>
      </main>
    </>
  );
}

function Raya() {
  return <hr className="mx-6 border-border md:mx-10" />;
}

function Aviso({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="px-6 py-3 text-sm text-destructive md:px-10">
      {children}
    </p>
  );
}

function sinDescargar() {
  return { default: () => <Aviso>Esta parte no se ha podido cargar. Vuelve a abrir la página.</Aviso> };
}
