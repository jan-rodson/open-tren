import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { circulacion } from "@/test/datos";
import { useDetalleTren, useTrazados } from "./use-mapa-data";

const dobles = vi.hoisted(() => ({
  respuestas: {} as Record<string, { data: unknown; error: unknown }>,
  /** Lo que devuelve cada código de tren. */
  circulaciones: {} as Record<string, { data: unknown; error: unknown }>,
  filtros: [] as string[],
}));

const VACIA = vi.hoisted(() => ({ data: null, error: null }));

vi.mock("@/integrations/supabase/client", () => ({
  supabase: {
    from: (tabla: string) => {
      let codigo = "";
      const consulta = {
        select: () => consulta,
        eq: (columna: string, valor: string) => {
          dobles.filtros.push(`${tabla}.${columna}=${valor}`);
          if (columna === "codigo_tren") codigo = valor;
          return consulta;
        },
        order: () => Promise.resolve(dobles.respuestas[tabla]),
        maybeSingle: () => Promise.resolve(dobles.circulaciones[codigo] ?? VACIA),
      };
      return consulta;
    },
  },
}));

const TREN = { codigo_tren: "001901", fecha: "2026-12-21" };

const envoltorio = () => {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
  );
};

describe("useDetalleTren", () => {
  beforeEach(() => {
    dobles.filtros.length = 0;
    dobles.circulaciones = {};
    dobles.respuestas = {
      circulaciones: { data: [], error: null },
      horarios: { data: [], error: null },
      observaciones: { data: [], error: null },
    };
  });

  const detalleDe = async (codigo_tren: string) => {
    const { result } = renderHook(() => useDetalleTren({ ...TREN, codigo_tren }), { wrapper: envoltorio() });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    return result.current.data;
  };

  it("pide cada tabla por código y fecha", async () => {
    expect(await detalleDe("001901")).toEqual({
      circulacion: null,
      otrosNumeros: [],
      horarios: [],
      observaciones: [],
    });
    expect(dobles.filtros).toEqual(
      ["circulaciones.codigo_tren", "circulaciones.principal", "horarios.codigo_tren", "observaciones.codigo_tren"].flatMap(
        (columna) => [`${columna}=001901`, `${columna.split(".")[0]}.fecha=2026-12-21`],
      ),
    );
  });

  it("con otro de sus números abre el tren principal", async () => {
    const principal = circulacion();
    const secundario = circulacion({ codigo_tren: "342621", principal: "001901" });
    dobles.circulaciones = {
      "342621": { data: secundario, error: null },
      "001901": { data: principal, error: null },
    };
    dobles.respuestas.circulaciones = { data: [secundario], error: null };

    expect(await detalleDe("342621")).toMatchObject({ circulacion: principal, otrosNumeros: [secundario] });
    expect(dobles.filtros).toContain("horarios.codigo_tren=001901");
    expect(dobles.filtros).not.toContain("horarios.codigo_tren=342621");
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

describe("useTrazados", () => {
  it("lee los tramos del archivo publicado", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ tramos: { "1-2": "abc" } })));

    const { result } = renderHook(() => useTrazados(), { wrapper: envoltorio() });

    await waitFor(() => expect(result.current.data).toEqual({ "1-2": "abc" }));
    vi.unstubAllGlobals();
  });
});
