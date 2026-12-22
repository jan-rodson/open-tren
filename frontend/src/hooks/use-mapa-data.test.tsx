import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useDetalleTren, useRetrasosTramo, useTrazados } from "./use-mapa-data";

const dobles = vi.hoisted(() => ({
  respuestas: {} as Record<string, { data: unknown; error: unknown }>,
  filtros: [] as string[],
  rpc: [] as unknown[][],
}));

vi.mock("@/integrations/supabase/client", () => ({
  supabase: {
    rpc: (...argumentos: unknown[]) => {
      dobles.rpc.push(argumentos);
      const consulta = {
        order: () => consulta,
        range: () => Promise.resolve(dobles.respuestas.tramos),
      };
      return consulta;
    },
    from: (tabla: string) => {
      const consulta = {
        select: () => consulta,
        eq: (columna: string, valor: string) => {
          dobles.filtros.push(`${tabla}.${columna}=${valor}`);
          return consulta;
        },
        order: () => Promise.resolve(dobles.respuestas[tabla]),
        maybeSingle: () => Promise.resolve(dobles.respuestas[tabla]),
      };
      return consulta;
    },
  },
}));

const TREN = { codigo_tren: "00190", fecha: "2026-12-21" };

const envoltorio = () => {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
  );
};

describe("useDetalleTren", () => {
  beforeEach(() => {
    dobles.filtros.length = 0;
    dobles.respuestas = {
      circulaciones: { data: null, error: null },
      horarios: { data: [], error: null },
      observaciones: { data: [], error: null },
    };
  });

  it("pide cada tabla por código y fecha", async () => {
    const { result } = renderHook(() => useDetalleTren(TREN), { wrapper: envoltorio() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual({ circulacion: null, horarios: [], observaciones: [] });
    expect(dobles.filtros).toEqual(
      ["circulaciones", "horarios", "observaciones"].flatMap((tabla) => [
        `${tabla}.codigo_tren=00190`,
        `${tabla}.fecha=2026-12-21`,
      ]),
    );
  });

  it("falla si falla alguna de las consultas", async () => {
    dobles.respuestas.observaciones = { data: null, error: new Error("sin conexión") };

    const { result } = renderHook(() => useDetalleTren(TREN), { wrapper: envoltorio() });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });

  it("no pide nada sin un tren elegido", () => {
    renderHook(() => useDetalleTren(null), { wrapper: envoltorio() });

    expect(dobles.filtros).toEqual([]);
  });
});

describe("useRetrasosTramo", () => {
  it("pide el periodo y los filtros elegidos", async () => {
    const tramo = { parada_a: "1", parada_b: "2", trenes: 3, delay_segundos: 60 };
    dobles.respuestas = { tramos: { data: [tramo], error: null } };
    const filtros = {
      origen: "Madrid",
      destino: null,
      fechaDesde: new Date(2026, 1, 18),
      fechaHasta: new Date(2026, 1, 25),
      tipoServicio: "AVE",
    };

    const { result } = renderHook(() => useRetrasosTramo(filtros), { wrapper: envoltorio() });

    await waitFor(() => expect(result.current.data).toEqual([tramo]));
    expect(dobles.rpc).toEqual([
      [
        "retraso_por_tramo",
        {
          p_desde: "2026-02-18",
          p_hasta: "2026-02-25",
          p_origen: "Madrid",
          p_destino: undefined,
          p_tipo: "AVE",
        },
      ],
    ]);
  });
});

describe("useTrazados", () => {
  it("lee los tramos del archivo publicado", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ tramos: { "1-2": "abc" } })));

    const { result } = renderHook(() => useTrazados(), { wrapper: envoltorio() });

    await waitFor(() => expect(result.current.data).toEqual({ "1-2": "abc" }));
    vi.unstubAllGlobals();
  });
});
