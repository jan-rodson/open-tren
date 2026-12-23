import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MapaTrenesProps } from "@/components/mapa/MapaTrenes";
import { completar } from "@/lib/trenes";
import { circulacion, horarios, posicion, SIN_FILTROS, viaje } from "@/test/datos";
import { Filtros, Viaje } from "@/tipos";
import SeccionMapa from "./SeccionMapa";

const dobles = vi.hoisted(() => ({
  posiciones: {} as Record<string, unknown>,
  detalle: {} as Record<string, unknown>,
  /** Lo que recibe el mapa en su último render. */
  mapa: {} as MapaTrenesProps,
}));

vi.mock("@/hooks/use-mapa", () => ({
  usePosiciones: () => dobles.posiciones,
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

const PARADAS = horarios().map((h) => h.parada);
const AHORA = Date.parse("2026-12-21T09:50:00Z");
const POSICIONES = [
  posicion({ capturado_en: "2026-12-21T09:49:30Z" }),
  posicion({
    vehiculo_id: "V2",
    codigo_tren: "041111",
    capturado_en: "2026-12-21T09:49:30Z",
    circulacion: circulacion({
      codigo_tren: "041111",
      delay_segundos: 900,
      ruta: { route_id: "R2", tipo_servicio: "ALVIA", origen_nombre: "Gijón", destino_nombre: "Oviedo" },
    }),
  }),
  posicion({ vehiculo_id: "V3", codigo_tren: "9999", fecha: null, circulacion: null, capturado_en: "2026-12-21T09:49:30Z" }),
];

const { ruta } = circulacion();
const calcular = (trenes: Viaje[]) => trenes.map((v) => completar(v, ruta, new Date(AHORA)));
const DEL_PERIODO = calcular([
  viaje({ codigo_tren: "000011", numero: "000011", delay_segundos: 300 }),
  viaje({ codigo_tren: "000021", numero: "000021", cancelado: true, delay_segundos: null }),
  viaje({
    codigo_tren: "000031",
    numero: "000031",
    delay_segundos: 1200,
    salida: "2026-12-21T07:00:00Z",
    llegada: "2026-12-21T08:30:00Z",
  }),
]);

function abrir(url = "/", filtros: Partial<Filtros> = {}, trenes = DEL_PERIODO) {
  history.replaceState(null, "", url);
  return render(
    <SeccionMapa
      filtros={{ ...SIN_FILTROS, ...filtros }}
      trenes={trenes}
      tramos={[{ parada_a: "00003", parada_b: "00004", trenes: 5, delay_segundos: 360 }]}
      paradas={PARADAS}
      cargando={false}
    />,
  );
}

describe("SeccionMapa", () => {
  afterEach(() => vi.useRealTimers());
  beforeEach(() => {
    vi.useFakeTimers({ now: AHORA, toFake: ["Date"] });
    dobles.posiciones = { data: POSICIONES, dataUpdatedAt: AHORA, isLoading: false, isError: false };
    dobles.detalle = {
      data: {
        circulacion: circulacion(),
        otrosNumeros: [],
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
    expect(dobles.mapa.seleccion).toEqual({ codigo_tren: "001901", fecha: "2026-12-21" });
    expect(dobles.mapa.tramos).toHaveLength(3);

    fireEvent.click(screen.getByRole("button", { name: "Todos los trenes" }));
    expect(screen.getByRole("tab", { name: "Ahora · 3" })).toBeInTheDocument();
  });

  it("con el botón de volver del navegador se vuelve a la lista", async () => {
    abrir();
    fireEvent.click(screen.getByRole("button", { name: /Madrid → Sevilla/ }));
    expect(location.search).toBe("?tren=001901&fecha=2026-12-21");

    history.back();

    expect(await screen.findByRole("tab", { name: "Ahora · 3" })).toBeInTheDocument();
  });

  it("abre directamente el tren de la URL y avisa si no tiene paradas guardadas", () => {
    dobles.detalle = {
      data: { circulacion: circulacion(), otrosNumeros: [], horarios: [], observaciones: [] },
      dataUpdatedAt: AHORA,
      isError: false,
    };
    abrir("/?tren=001901&fecha=2026-12-21");

    expect(screen.getByText(/No hay paradas guardadas/)).toBeInTheDocument();
  });

  it("no enseña retrasos de un tren cancelado", () => {
    dobles.detalle = {
      data: {
        circulacion: circulacion({ cancelado: true }),
        otrosNumeros: [],
        horarios: horarios(),
        observaciones: [],
      },
      dataUpdatedAt: AHORA,
      isError: false,
    };
    abrir("/?tren=001901&fecha=2026-12-21");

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
    const encontrados = calcular([viaje({ codigo_tren: "041111", numero: "041111" })]);
    abrir("/?tren=001901&fecha=2026-12-21", { tipoServicio: "ALVIA" }, encontrados);
    expect(dobles.mapa.posiciones.map((p) => p.vehiculo_id)).toEqual(["V2", "V1"]);

    fireEvent.click(screen.getByRole("button", { name: "Todos los trenes" }));
    expect(screen.getByRole("tab", { name: "Ahora · 1" })).toBeInTheDocument();
    expect(dobles.mapa.posiciones.map((p) => p.vehiculo_id)).toEqual(["V2"]);
  });

  it("en «Ahora» solo cuenta los trenes que están en el trayecto encontrado", () => {
    const enMapa = (filtros: Partial<Filtros>, [salida, llegada]: string[]) => {
      const { unmount } = abrir("/", filtros, calcular([viaje({ salida, llegada })]));
      const total = dobles.mapa.posiciones.length;
      unmount();
      return total;
    };
    const antes = ["2026-12-21T07:00:00Z", "2026-12-21T09:00:00Z"];
    const durante = ["2026-12-21T09:00:00Z", "2026-12-21T11:00:00Z"];
    const despues = ["2026-12-21T10:30:00Z", "2026-12-21T11:00:00Z"];

    const porTipo = { tipoServicio: "AVE" };
    expect([antes, durante, despues].map((horas) => enMapa(porTipo, horas))).toEqual([0, 1, 0]);
    // A quien lo espera en una parada le interesa ver dónde está.
    const porOrigen = { origen: PARADAS[1] };
    expect([antes, durante, despues].map((horas) => enMapa(porOrigen, horas))).toEqual([0, 1, 1]);
  });

  it("al buscar un trayecto enseña sus trenes, también los que aún no tienen datos", () => {
    const [madrid, , cordoba] = PARADAS;
    const encontrados = calcular([
      viaje({ codigo_tren: "001901", numero: "342621", delay_segundos: 600 }),
      viaje({ delay_segundos: null, salida: "2026-12-21T08:00:00Z" }),
      viaje({ delay_segundos: null, salida: "2026-12-21T18:00:00Z", llegada: "2026-12-21T19:30:00Z" }),
    ]);
    abrir("/", { origen: madrid, destino: cordoba }, encontrados);

    expect(screen.getByText("Horas y retraso desde Madrid hasta Córdoba")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /→/ }).map((t) => t.textContent)).toEqual([
      expect.stringMatching(/00190 · 21\/12 19:00–20:30Programado$/),
      expect.stringMatching(/34262 · 21\/12 10:00–12:00\+10 min$/),
      expect.stringMatching(/Sin datos$/),
    ]);
  });

  it("por tipo no enseña los trenes de los que no se sabe nada", () => {
    const encontrados = calcular([viaje(), viaje({ codigo_tren: "000011", delay_segundos: null })]);
    abrir("/", { tipoServicio: "AVE" }, encontrados);

    expect(screen.getByRole("tab", { name: "Últimos 30 días · 1" })).toBeInTheDocument();
  });

  it("explica que no hay trenes directos entre dos paradas", () => {
    abrir("/", { origen: PARADAS[3], destino: PARADAS[0] }, []);

    expect(screen.getByText(/Ningún tren directo hace ese trayecto/)).toBeInTheDocument();
  });

  it("en la ficha dice los otros números del tren", () => {
    const otro = (codigo_tren: string, tipo_servicio: string) =>
      circulacion({ codigo_tren, principal: "001901", ruta: { ...ruta!, tipo_servicio } });
    dobles.detalle = {
      ...dobles.detalle,
      data: {
        ...(dobles.detalle.data as object),
        otrosNumeros: [otro("001902", "AVE"), otro("342621", "AVANT"), otro("342622", "AVANT")],
      },
    };
    // Un enlace con otro de sus números abre el mismo tren.
    abrir("/?tren=342621&fecha=2026-12-21");

    expect(screen.getByText("También se vende como AVANT 34262 (Madrid → Sevilla)")).toBeInTheDocument();
    expect(dobles.mapa.seleccion).toEqual({ codigo_tren: "001901", fecha: "2026-12-21" });
  });

  it.each([
    ["el trayecto buscado, si es solo una parte del recorrido", { subida: "00003", bajada: "00002" }, "Toledo, Córdoba"],
    ["lo que falta, si es el recorrido entero", {}, "Córdoba, Sevilla"],
  ])("en la ficha destaca %s", (_, trayecto, destacadas) => {
    abrir("/?tren=001901&fecha=2026-12-21", {}, calcular([viaje(trayecto)]));

    const nombres = PARADAS.map(({ nombre }) => nombre);
    const enGris = (nombre: string) => screen.getByText(nombre).closest("ol, .text-muted-foreground")?.tagName !== "OL";
    expect(nombres.filter((nombre) => !enGris(nombre)).join(", ")).toBe(destacadas);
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
      expect.stringMatching(/00003 · 21\/12 08:00–09:30\+20 min/),
      expect.stringMatching(/00001 · 21\/12 10:00–12:00\+5 min/),
      expect.stringMatching(/00002.*Cancelado/),
    ]);

    fireEvent.click(screen.getByRole("button", { name: "Más recientes" }));
    expect(trenes()[2]).toContain("00003");
  });

  it("avisa si fallan las posiciones", () => {
    dobles.posiciones = { data: undefined, dataUpdatedAt: 0, isLoading: false, isError: true };
    abrir();

    expect(screen.getByRole("alert")).toHaveTextContent("No se han podido cargar las posiciones");
  });
});
