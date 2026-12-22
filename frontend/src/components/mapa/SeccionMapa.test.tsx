import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MapaTrenesProps } from "@/components/mapa/MapaTrenes";
import { computeFields } from "@/lib/train-utils";
import { circulacion, horarios, posicion } from "@/test/datos";
import { Filters } from "@/types/train";
import SeccionMapa from "./SeccionMapa";

const dobles = vi.hoisted(() => ({
  posiciones: {} as Record<string, unknown>,
  detalle: {} as Record<string, unknown>,
  /** Lo que recibe el mapa en su último render. */
  mapa: {} as MapaTrenesProps,
}));

vi.mock("@/hooks/use-mapa-data", () => ({
  usePosiciones: () => dobles.posiciones,
  useParadas: () => ({ data: horarios().map((h) => h.paradas) }),
  useRetrasosTramo: () => ({
    data: [{ parada_a: "00003", parada_b: "00004", trenes: 5, delay_segundos: 360 }],
  }),
  useDetalleTren: () => dobles.detalle,
  useTrazados: () => ({ data: undefined, isPending: false }),
}));
vi.mock("@/components/mapa/MapaTrenes", () => ({
  MapaTrenes: (props: MapaTrenesProps) => {
    dobles.mapa = props;
    return null;
  },
}));
vi.mock("@/components/mapa/GraficoRetraso", () => ({ GraficoRetraso: () => <p>Gráfica</p> }));

const AHORA = Date.parse("2026-12-21T09:50:00Z");
const POSICIONES = [
  posicion({ capturado_en: "2026-12-21T09:49:30Z" }),
  posicion({
    vehiculo_id: "V2",
    codigo_tren: "04111",
    capturado_en: "2026-12-21T09:49:30Z",
    circulaciones: circulacion({
      codigo_tren: "04111",
      delay_segundos: 900,
      rutas: { route_id: "R2", tipo_servicio: "ALVIA", origen_nombre: "Gijón", destino_nombre: "Oviedo" },
    }),
  }),
  posicion({ vehiculo_id: "V3", codigo_tren: "9999", fecha: null, circulaciones: null, capturado_en: "2026-12-21T09:49:30Z" }),
];

const SIN_FILTROS: Filters = {
  origen: null,
  destino: null,
  fechaDesde: undefined,
  fechaHasta: undefined,
  tipoServicio: null,
};

const DEL_PERIODO = [
  circulacion({ codigo_tren: "0001", delay_segundos: 300 }),
  circulacion({ codigo_tren: "0002", cancelado: true }),
  circulacion({ codigo_tren: "0003", delay_segundos: 1200, hora_salida: "08:00:00" }),
].map((c) => computeFields(c, new Date(AHORA)));

const abrir = (url = "/", filtros: Partial<Filters> = {}) =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <SeccionMapa filters={{ ...SIN_FILTROS, ...filtros }} circulaciones={DEL_PERIODO} isLoading={false} />
    </MemoryRouter>,
  );

describe("SeccionMapa", () => {
  afterEach(() => vi.useRealTimers());
  beforeEach(() => {
    vi.useFakeTimers({ now: AHORA, toFake: ["Date"] });
    dobles.posiciones = { data: POSICIONES, dataUpdatedAt: AHORA, isLoading: false, isError: false };
    dobles.detalle = {
      data: {
        circulacion: circulacion(),
        horarios: horarios(),
        observaciones: [
          { capturado_en: "2026-12-21T09:25:00Z", parada_id: "00003", delay_segundos: 480 },
          { capturado_en: "2026-12-21T09:45:00Z", parada_id: "00002", delay_segundos: 720 },
        ],
      },
      dataUpdatedAt: AHORA,
      isError: false,
    };
  });

  it("lista los trenes de más a menos retraso y cuenta también los que no tienen datos", () => {
    abrir();

    const trenes = screen.getAllByRole("button", { name: /→/ });
    expect(trenes.map((t) => t.textContent)).toEqual([
      expect.stringContaining("Gijón → Oviedo"),
      expect.stringContaining("Madrid → Sevilla"),
    ]);
    expect(trenes[0]).toHaveTextContent("+15 min");
    expect(screen.getByRole("tab", { name: "Ahora · 3" })).toBeInTheDocument();
    expect(screen.getByText("Sin datos: 1")).toBeInTheDocument();
    expect(dobles.mapa.posiciones).toHaveLength(3);
  });

  it("muestra el retraso por parada del tren elegido y vuelve a la lista", () => {
    abrir();
    fireEvent.click(screen.getByRole("button", { name: /Madrid → Sevilla/ }));

    const [madrid, toledo, cordoba, sevilla] = screen
      .getAllByRole("listitem")
      .filter((li) => li.closest("ol"));
    expect(within(madrid).getByText("sin dato")).toBeInTheDocument();
    expect(madrid).toHaveTextContent("10:00"); // 09:00 UTC en Madrid
    expect(toledo).toHaveTextContent("+8 min");
    expect(cordoba).toHaveTextContent("próxima+12 min");
    expect(sevilla).not.toHaveTextContent("min");
    expect(screen.getByText("Gráfica")).toBeInTheDocument();
    expect(dobles.mapa.seleccion).toEqual({ codigo_tren: "00190", fecha: "2026-12-21" });
    expect(dobles.mapa.tramos).toHaveLength(3);

    fireEvent.click(screen.getByRole("button", { name: "Todos los trenes" }));
    expect(screen.getByRole("tab", { name: "Ahora · 3" })).toBeInTheDocument();
  });

  it("abre directamente el tren de la URL y avisa si no tiene paradas guardadas", () => {
    dobles.detalle = {
      data: { circulacion: circulacion(), horarios: [], observaciones: [] },
      dataUpdatedAt: AHORA,
      isError: false,
    };
    abrir("/?tren=00190&fecha=2026-12-21");

    expect(screen.getByText(/No hay paradas guardadas/)).toBeInTheDocument();
  });

  it("no enseña retrasos de un tren cancelado", () => {
    dobles.detalle = {
      data: { circulacion: circulacion({ cancelado: true }), horarios: horarios(), observaciones: [] },
      dataUpdatedAt: AHORA,
      isError: false,
    };
    abrir("/?tren=00190&fecha=2026-12-21");

    expect(screen.getByText("Cancelado")).toBeInTheDocument();
    expect(screen.queryByText("sin dato")).not.toBeInTheDocument();
    expect(screen.queryByText("próxima")).not.toBeInTheDocument();
    expect(dobles.mapa.tramos.some((t) => t.recorrido)).toBe(false);
  });

  it("no pinta trenes con posiciones antiguas", () => {
    dobles.posiciones = { ...dobles.posiciones, dataUpdatedAt: AHORA + 60 * 60 * 1000 };
    abrir();

    expect(screen.getByText(/no circula ningún tren/)).toBeInTheDocument();
    expect(dobles.mapa.posiciones).toEqual([]);
  });

  it("aplica los filtros sin esconder el tren elegido", () => {
    abrir("/?tren=00190&fecha=2026-12-21", { tipoServicio: "ALVIA" });
    expect(dobles.mapa.posiciones.map((p) => p.vehiculo_id)).toEqual(["V2", "V1"]);

    fireEvent.click(screen.getByRole("button", { name: "Todos los trenes" }));
    expect(screen.getByRole("tab", { name: "Ahora · 1" })).toBeInTheDocument();
    expect(dobles.mapa.posiciones.map((p) => p.vehiculo_id)).toEqual(["V2"]);
  });

  it("pinta el retraso medio de la red, que deja paso al recorrido del tren elegido", () => {
    abrir();

    expect(dobles.mapa.red.map(({ clave, retraso }) => [clave, retraso])).toEqual([["00003-00004", 6]]);
    expect(dobles.mapa.filtro).toBeNull();
    expect(screen.getByText(/Líneas: retraso medio \(últimos 30 días\)/)).toBeInTheDocument();
  });

  it("con un periodo pasado no enseña los trenes de ahora, sino los de esos días", () => {
    const dia = new Date(2026, 1, 21);
    abrir("/", { fechaDesde: dia, fechaHasta: dia });

    expect(dobles.mapa.posiciones).toEqual([]);
    expect(screen.queryByRole("tab", { name: /Ahora/ })).not.toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "21 feb 2026 · 3" })).toBeInTheDocument();
    const trenes = () => screen.getAllByRole("button", { name: /→/ }).map((t) => t.textContent);
    expect(trenes()).toEqual([
      expect.stringMatching(/0003 · 21\/12 08:00\+20 min/),
      expect.stringMatching(/0001 · 21\/12 10:00\+5 min/),
      expect.stringMatching(/0002.*Cancelado/),
    ]);

    fireEvent.click(screen.getByRole("button", { name: "Más recientes" }));
    expect(trenes()[2]).toContain("0003");
  });

  it("avisa si fallan las posiciones", () => {
    dobles.posiciones = { data: undefined, dataUpdatedAt: 0, isLoading: false, isError: true };
    abrir();

    expect(screen.getByRole("alert")).toHaveTextContent("No se han podido cargar las posiciones");
  });
});
