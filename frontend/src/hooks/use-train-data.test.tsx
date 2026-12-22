import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { INTERVALO_RECARGA_MS, useCirculaciones } from "./use-train-data";

/** Último día (`lte`) de cada consulta que llega a la base. */
const diasFinales = vi.hoisted(() => [] as string[]);
const filtrosOr = vi.hoisted(() => [] as string[]);

vi.mock("@/integrations/supabase/client", () => {
  const consulta = {
    select: () => consulta,
    gte: () => consulta,
    lte: (_columna: string, valor: string) => {
      diasFinales.push(valor);
      return consulta;
    },
    or: (filtro: string) => {
      filtrosOr.push(filtro);
      return consulta;
    },
    order: () => consulta,
    range: () => Promise.resolve({ data: [], error: null }),
  };
  return { supabase: { from: () => consulta } };
});

const SIN_FILTROS = {
  origen: null,
  destino: null,
  fechaDesde: undefined,
  fechaHasta: undefined,
  tipoServicio: null,
};

describe("useCirculaciones", () => {
  beforeEach(() => {
    diasFinales.length = 0;
    vi.useFakeTimers();
  });
  afterEach(() => vi.useRealTimers());

  it("recarga con la página abierta y pasa al día siguiente a medianoche", async () => {
    vi.setSystemTime(new Date("2026-12-21T22:58:00Z")); // 23:58 en Madrid
    const cliente = new QueryClient();
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
    );

    const { result, unmount } = renderHook(() => useCirculaciones(SIN_FILTROS), { wrapper });
    await act(() => vi.advanceTimersByTimeAsync(100));
    expect(diasFinales).toEqual(["2026-12-21"]);
    expect(filtrosOr).toEqual(["con_datos.is.true,cancelado.is.true"]);
    const primeraCarga = result.current.dataUpdatedAt;

    await act(() => vi.advanceTimersByTimeAsync(INTERVALO_RECARGA_MS));
    expect(diasFinales).toEqual(["2026-12-21", "2026-12-22"]);
    expect(result.current.dataUpdatedAt).toBeGreaterThan(primeraCarga);

    unmount();
    cliente.clear();
  });
});
