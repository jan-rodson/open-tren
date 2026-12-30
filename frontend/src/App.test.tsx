import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useTrenElegido } from "@/hooks/use-direccion";
import { recuperarTema } from "@/lib/tema";
import { circulacion, horarios, SIN_FILTROS, viaje } from "@/test/datos";
import { Filtros, Tren } from "@/tipos";
import App from "./App";

const dobles = vi.hoisted(() => ({
  consulta: {} as Record<string, unknown>,
  /** Trenes que reciben los gráficos en su último render. */
  graficos: null as Tren[] | null,
  /** Lo que recibe el mapa en su último render. */
  mapa: {} as { filtros: Filtros; trenes: Tren[] },
}));

vi.mock("@/hooks/use-trenes", () => ({
  useRutas: () => ({ data: new Map([["R1", circulacion().ruta]]) }),
  useParadas: () => ({ data: PARADAS }),
  useDestinos: () => ({ data: undefined }),
  useBusqueda: () => dobles.consulta,
}));
vi.mock("@/components/mapa/SeccionMapa", () => ({
  default: function MapaFalso(props: typeof dobles.mapa) {
    dobles.mapa = props;
    return <p>Mapa de {useTrenElegido()?.codigo_tren ?? "todos"}</p>;
  },
}));
vi.mock("@/components/graficos/Graficos", () => ({
  default: ({ trenes }: { trenes: Tren[] }) => {
    dobles.graficos = trenes;
    return null;
  },
}));

const PARADAS = horarios().map((h) => h.parada);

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

/** Lo que dice el indicador con ese nombre. */
const indicador = (nombre: string) => screen.getByText(nombre).nextElementSibling?.textContent;

describe("App", () => {
  beforeEach(() => {
    history.replaceState(null, "", "/");
    dobles.graficos = null;
    dobles.consulta = consultaA("2026-12-21T12:00:00Z");
  });

  it("solo cuenta en los indicadores los trenes con datos que han llegado y no están cancelados", () => {
    render(<App />);

    expect(indicador("Trenes medidos")).toBe("2");
    expect(indicador("Con 5 min o más de retraso")).toBe("50%");
    expect(indicador("Retraso mediano")).toBe("5 min");
    expect(indicador("Retraso medio sobre el trayecto")).toBe("4,2%");
    expect(indicador("Cancelados")).toBe("1");
  });

  it("pasa a los gráficos los mismos trenes que a los indicadores", async () => {
    render(<App />);

    await waitFor(() => expect(dobles.graficos?.map((t) => t.codigo_tren)).toEqual(["retrasado", "puntual"]));
  });

  it("pone los indicadores encima del mapa y le pasa los trenes del periodo", async () => {
    render(<App />);

    const mapa = await screen.findByText("Mapa de todos");
    expect(screen.getByText("Trenes medidos").compareDocumentPosition(mapa)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(dobles.mapa.trenes).toHaveLength(TRENES.length);
  });

  it("al filtrar quita el tren elegido, para que el mapa enseñe el resultado", async () => {
    history.replaceState(null, "", "/?tren=00190&fecha=2026-12-21");
    render(<App />);
    expect(await screen.findByText("Mapa de 00190")).toBeInTheDocument();

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Tipo de servicio" }), { key: "Enter" });
    fireEvent.keyDown(screen.getByRole("option", { name: "AVE" }), { key: "Enter" });

    expect(await screen.findByText("Mapa de todos")).toBeInTheDocument();
    expect(dobles.mapa.filtros.tipoServicio).toBe("AVE");
    history.back();
    expect(await screen.findByText("Mapa de 00190")).toBeInTheDocument();
  });

  it("lee los filtros de la dirección", async () => {
    history.replaceState(null, "", "/?numero=AVE+03162&origen=00002&destino=99999&desde=2026-03-01&hasta=2026-03-13&tipo=ave");
    render(<App />);
    await screen.findByText("Mapa de todos");

    expect(dobles.mapa.filtros).toEqual({
      numero: "03162",
      origen: PARADAS[2],
      destino: { parada_id: "99999", nombre: "99999" }, // No está en la lista.
      fechaDesde: new Date(2026, 2, 1),
      fechaHasta: new Date(2026, 2, 13),
      tipoServicio: "AVE",
    });
  });

  it("no hace caso de una fecha mal escrita en la dirección", async () => {
    history.replaceState(null, "", "/?desde=ayer&hasta=2026-03-13");
    render(<App />);
    await screen.findByText("Mapa de todos");

    expect(dobles.mapa.filtros).toEqual(SIN_FILTROS);
  });

  it("busca entre dos estaciones escribiendo parte del nombre, sin tildes", async () => {
    render(<App />);
    await screen.findByText("Mapa de todos");

    fireEvent.click(screen.getByRole("combobox", { name: "Origen" }));
    fireEvent.change(screen.getByPlaceholderText("Busca una estación"), { target: { value: "cordo" } });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Córdoba"]);
    fireEvent.click(screen.getByRole("option", { name: "Córdoba" }));

    fireEvent.click(screen.getByRole("combobox", { name: "Destino" }));
    fireEvent.click(screen.getByRole("option", { name: "Sevilla" }));

    const { origen, destino } = dobles.mapa.filtros;
    expect([origen?.nombre, destino?.nombre]).toEqual(["Córdoba", "Sevilla"]);
    expect(location.search).toBe("?origen=00002&destino=00001");

    fireEvent.click(screen.getByRole("combobox", { name: "Origen: Córdoba" }));
    fireEvent.click(screen.getByRole("option", { name: "Cualquier estación" }));
    expect(dobles.mapa.filtros.origen).toBeNull();
  });

  it("busca el número del billete, pegado con el tipo, y se borra al quitar los filtros", async () => {
    render(<App />);
    await screen.findByText("Mapa de todos");
    const campo = screen.getByRole("searchbox", { name: "Número de tren" });

    fireEvent.change(campo, { target: { value: "AVE 03162" } });

    await waitFor(() => expect(dobles.mapa.filtros.numero).toBe("03162"));
    fireEvent.click(screen.getByRole("button", { name: "opentren" }));
    expect(dobles.mapa.filtros.numero).toBeNull();
    expect(campo).toHaveValue("");
  });

  it("cuenta un tren como llegado al recargar después de su hora, aunque los datos no cambien", () => {
    const { rerender } = render(<App />);
    expect(indicador("Trenes medidos")).toBe("2");

    dobles.consulta = consultaA("2026-12-21T21:05:00Z"); // 22:05 en Madrid
    rerender(<App />);

    expect(indicador("Trenes medidos")).toBe("3");
  });

  it("sin trenes medidos no da un 0 por bueno", () => {
    dobles.consulta = { ...consultaA("2026-12-21T12:00:00Z"), data: { trenes: [], tramos: [] } };

    render(<App />);

    const sinDato = ["Con 5 min o más de retraso", "Retraso medio", "Retraso mediano", "Retraso medio sobre el trayecto"];
    expect(sinDato.map(indicador)).toEqual(["—", "—", "—", "—"]);
  });

  it("explica el corte de los retrasos al consultar el día del cambio", () => {
    history.replaceState(null, "", "/?desde=2026-12-29&hasta=2026-12-29");
    render(<App />);

    expect(screen.getByText(/Renfe dejó de incluir el retraso/)).toBeInTheDocument();
  });

  it("omite el aviso para un periodo que termina antes del corte", () => {
    history.replaceState(null, "", "/?desde=2026-12-21&hasta=2026-12-28");
    render(<App />);

    expect(screen.queryByText(/Renfe dejó de incluir el retraso/)).not.toBeInTheDocument();
  });

  it("muestra el error en vez de decir que no hay datos", () => {
    dobles.consulta = { data: undefined, isLoading: false, isError: true, dataUpdatedAt: 0 };

    render(<App />);

    expect(screen.getByRole("alert")).toHaveTextContent("No se han podido cargar los datos");
  });

  it("si una parte no se descarga, el resto se sigue viendo", async () => {
    vi.resetModules();
    vi.doMock("@/components/mapa/SeccionMapa", () => Promise.reject(new Error("sin red")));
    const { default: SinMapa } = await import("./App");

    render(<SinMapa />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Esta parte no se ha podido cargar");
    expect(indicador("Trenes medidos")).toBe("2");
  });

  it("recuerda el tema elegido", () => {
    const oscuro = () => document.documentElement.classList.contains("dark");
    recuperarTema();
    expect(oscuro()).toBe(true);

    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /tema/ }));
    expect(oscuro()).toBe(false);

    document.documentElement.classList.add("dark"); // como al volver a abrir la página
    recuperarTema();
    expect(oscuro()).toBe(false);
  });
});
