import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { circulacion, horarios, viaje } from "@/test/datos";
import { CirculacionComputed, Filters } from "@/types/train";
import Index from "./Index";

const dobles = vi.hoisted(() => ({
  consulta: {} as Record<string, unknown>,
  /** Código de los trenes que recibe cada gráfico en su último render. */
  graficos: {} as Record<string, string[]>,
  generarPdf: vi.fn(),
  /** Lo que recibe el mapa en su último render. */
  mapa: {} as { filters: Filters; circulaciones: CirculacionComputed[] },
}));

/** Gráfico falso que apunta qué trenes recibe. */
const grafico = vi.hoisted(() => (nombre: string) => ({ data }: { data: { codigo_tren: string }[] }) => {
  dobles.graficos[nombre] = data.map((c) => c.codigo_tren);
  return null;
});

vi.mock("@/hooks/use-train-data", () => ({
  useRutas: () => ({ data: [circulacion().rutas] }),
  useParadas: () => ({ data: PARADAS }),
  useDestinos: () => ({ data: undefined }),
  useBusqueda: () => dobles.consulta,
}));
vi.mock("@/components/mapa/SeccionMapa", () => ({
  default: function MapaFalso(props: typeof dobles.mapa) {
    dobles.mapa = props;
    return <p>Mapa en {useLocation().search || "/"}</p>;
  },
}));
vi.mock("@/lib/pdf-report", () => ({ generatePdfReport: dobles.generarPdf }));
vi.mock("@/components/dashboard/charts/ScatterChart", () => ({ RouteScatterChart: grafico("rutas") }));
vi.mock("@/components/dashboard/charts/BarChart", () => ({ ServiceBarChart: grafico("servicios") }));
vi.mock("@/components/dashboard/charts/HistogramChart", () => ({ HistogramChart: grafico("histograma") }));
vi.mock("@/components/dashboard/charts/LineChart", () => ({ TemporalLineChart: grafico("evolucion") }));

const PARADAS = horarios().map((h) => h.paradas);

const TRENES = [
  viaje({ codigo_tren: "retrasado", delay_segundos: 600 }),
  viaje({ codigo_tren: "puntual" }),
  viaje({ codigo_tren: "sin-datos", delay_segundos: null }),
  viaje({ codigo_tren: "cancelado", cancelado: true, delay_segundos: null }),
  viaje({ codigo_tren: "sale-luego", salida: "2026-12-21T19:00:00Z", llegada: "2026-12-21T21:00:00Z" }),
  viaje({ codigo_tren: "otro-dia", salida: "2026-12-24T09:00:00Z", llegada: "2026-12-24T11:00:00Z" }),
];

const consultaA = (instante: string) => ({
  data: { trenes: TRENES, tramos: [] },
  isLoading: false,
  isError: false,
  dataUpdatedAt: Date.parse(instante),
});

/** Valor que muestra la tarjeta KPI con esa etiqueta. */
const kpi = (etiqueta: string) => screen.getByText(etiqueta).previousElementSibling?.textContent;

describe("Index", () => {
  beforeEach(() => {
    dobles.graficos = {};
    dobles.generarPdf.mockReset().mockResolvedValue(undefined);
    dobles.consulta = consultaA("2026-12-21T12:00:00Z");
  });

  it("solo cuenta en los KPIs los trenes con datos que han salido y no están cancelados", () => {
    render(<Index />, { wrapper: MemoryRouter });

    expect(kpi("Trenes con datos")).toBe("2");
    expect(kpi("% con retraso")).toBe("50.0%");
    expect(kpi("Cancelados")).toBe("1");
  });

  it("pasa a los cuatro gráficos los mismos trenes que a los KPIs", () => {
    render(<Index />, { wrapper: MemoryRouter });

    const medidos = ["retrasado", "puntual"];
    expect(dobles.graficos).toEqual({
      rutas: medidos,
      servicios: medidos,
      histograma: medidos,
      evolucion: medidos,
    });
  });

  it("pone los KPIs encima del mapa y le pasa los trenes del periodo", async () => {
    render(<Index />, { wrapper: MemoryRouter });

    const mapa = await screen.findByText("Mapa en /");
    expect(screen.getByText("Trenes con datos").compareDocumentPosition(mapa)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(dobles.mapa.circulaciones).toHaveLength(TRENES.length);
  });

  it("al filtrar quita el tren elegido, para que el mapa enseñe el resultado", async () => {
    render(
      <MemoryRouter initialEntries={["/?tren=00190&fecha=2026-12-21"]}>
        <Index />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/tren=00190/)).toBeInTheDocument();

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Tipo de servicio" }), { key: "Enter" });
    fireEvent.keyDown(screen.getByRole("option", { name: "AVE" }), { key: "Enter" });

    expect(await screen.findByText("Mapa en /")).toBeInTheDocument();
    expect(dobles.mapa.filters.tipoServicio).toBe("AVE");
  });

  it("busca entre dos estaciones escribiendo parte del nombre, sin tildes", async () => {
    render(<Index />, { wrapper: MemoryRouter });
    await screen.findByText("Mapa en /");

    fireEvent.click(screen.getByRole("combobox", { name: "Origen" }));
    fireEvent.change(screen.getByPlaceholderText("Busca una estación"), { target: { value: "cordo" } });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Córdoba"]);
    fireEvent.click(screen.getByRole("option", { name: "Córdoba" }));

    fireEvent.click(screen.getByRole("combobox", { name: "Destino" }));
    fireEvent.click(screen.getByRole("option", { name: "Sevilla" }));

    const { origen, destino } = dobles.mapa.filters;
    expect([origen?.nombre, destino?.nombre]).toEqual(["Córdoba", "Sevilla"]);

    fireEvent.click(screen.getByRole("combobox", { name: "Origen: Córdoba" }));
    fireEvent.click(screen.getByRole("option", { name: "Cualquier estación" }));
    expect(dobles.mapa.filters.origen).toBeNull();
  });

  it("busca el número del billete, pegado con el tipo, y se borra al quitar los filtros", async () => {
    render(<Index />, { wrapper: MemoryRouter });
    await screen.findByText("Mapa en /");
    const campo = screen.getByRole("searchbox", { name: "Número de tren" });

    fireEvent.change(campo, { target: { value: "AVE 03162" } });

    await waitFor(() => expect(dobles.mapa.filters.numero).toBe("03162"));
    fireEvent.click(screen.getByRole("heading", { name: "opentren" }));
    expect(dobles.mapa.filters.numero).toBeNull();
    expect(campo).toHaveValue("");
  });

  it("genera el PDF con los mismos trenes y los cancelados aparte", async () => {
    render(<Index />, { wrapper: MemoryRouter });
    fireEvent.click(screen.getByRole("button", { name: /pdf|informe/i }));

    await waitFor(() => expect(dobles.generarPdf).toHaveBeenCalledOnce());
    const [, datos, cancelados] = dobles.generarPdf.mock.calls[0];
    expect(datos.map((c: CirculacionComputed) => c.codigo_tren)).toEqual(["retrasado", "puntual"]);
    expect(cancelados).toBe(1);
  });

  it("cuenta un tren como salido al recargar después de su hora, aunque los datos no cambien", () => {
    const { rerender } = render(<Index />, { wrapper: MemoryRouter });
    expect(kpi("Trenes con datos")).toBe("2");

    dobles.consulta = consultaA("2026-12-21T19:05:00Z"); // 20:05 en Madrid
    rerender(<Index />);

    expect(kpi("Trenes con datos")).toBe("3");
  });

  it("muestra el error en vez de decir que no hay datos", () => {
    dobles.consulta = { data: undefined, isLoading: false, isError: true, dataUpdatedAt: 0 };

    render(<Index />, { wrapper: MemoryRouter });

    expect(screen.getByRole("alert")).toHaveTextContent("No se han podido cargar los datos");
  });
});
