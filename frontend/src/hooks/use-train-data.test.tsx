import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { horarios, SIN_FILTROS, viaje } from "@/test/datos";
import { INTERVALO_RECARGA_MS, useBusqueda, useDestinos } from "./use-train-data";

const rpc = vi.hoisted(() => vi.fn());
vi.mock("@/integrations/supabase/client", () => ({ supabase: { rpc } }));

const [MADRID, , , SEVILLA] = horarios().map((h) => h.paradas);

const envoltorio = () => {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
  );
};

beforeEach(() => rpc.mockReset());

describe("useBusqueda", () => {
  afterEach(() => vi.useRealTimers());

  it("recarga con la página abierta y pasa al día siguiente a medianoche", async () => {
    vi.useFakeTimers({ now: new Date("2026-12-21T22:58:00Z") }); // 23:58 en Madrid
    rpc.mockResolvedValue({ data: { trenes: [], tramos: [] }, error: null });
    const diasFinales = () => rpc.mock.calls.map(([, { p_hasta }]) => p_hasta);

    const { result, unmount } = renderHook(() => useBusqueda(SIN_FILTROS), { wrapper: envoltorio() });
    await act(() => vi.advanceTimersByTimeAsync(100));
    expect(diasFinales()).toEqual(["2026-12-21"]);
    const primeraCarga = result.current.dataUpdatedAt;

    await act(() => vi.advanceTimersByTimeAsync(INTERVALO_RECARGA_MS));
    expect(diasFinales()).toEqual(["2026-12-21", "2026-12-22"]);
    expect(result.current.dataUpdatedAt).toBeGreaterThan(primeraCarga);
    unmount();
  });

  it("busca por el identificador de las paradas, el tipo y el número", async () => {
    const encontrado = { trenes: [viaje()], tramos: [] };
    rpc.mockResolvedValue({ data: encontrado, error: null });
    const filtros = {
      numero: "3162",
      origen: MADRID,
      destino: SEVILLA,
      fechaDesde: new Date(2026, 1, 18),
      fechaHasta: new Date(2026, 1, 25),
      tipoServicio: "AVE",
    };

    const { result } = renderHook(() => useBusqueda(filtros), { wrapper: envoltorio() });

    await waitFor(() => expect(result.current.data).toEqual(encontrado));
    // Con otro método que no sea GET, nginx rechaza la petición.
    expect(rpc).toHaveBeenCalledExactlyOnceWith(
      "buscar_trenes",
      {
        p_desde: "2026-02-18",
        p_hasta: "2026-02-25",
        p_origen: MADRID.parada_id,
        p_destino: SEVILLA.parada_id,
        p_tipo: "AVE",
        p_numero: "3162",
      },
      { get: true },
    );
  });
});

describe("useDestinos", () => {
  it("solo pregunta si hay un origen", async () => {
    rpc.mockResolvedValue({ data: [SEVILLA.parada_id], error: null });
    const { result, rerender } = renderHook((filtros) => useDestinos(filtros), {
      wrapper: envoltorio(),
      initialProps: SIN_FILTROS,
    });
    expect(rpc).not.toHaveBeenCalled();

    rerender({ ...SIN_FILTROS, origen: MADRID });

    await waitFor(() => expect(result.current.data).toEqual(new Set([SEVILLA.parada_id])));
    expect(rpc.mock.calls[0][1].p_origen).toBe(MADRID.parada_id);
    expect(rpc.mock.calls[0][2]).toEqual({ get: true });
  });
});
