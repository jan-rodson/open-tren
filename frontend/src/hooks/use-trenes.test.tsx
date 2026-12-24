import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { crearEnvoltorio, simularApi } from "@/test/api";
import { horarios, SIN_FILTROS, viaje } from "@/test/datos";
import { INTERVALO_RECARGA_MS, useBusqueda, useDestinos, useRutas } from "./use-trenes";

const [MADRID, , , SEVILLA] = horarios().map((h) => h.parada);

describe("useBusqueda", () => {
  afterEach(() => vi.useRealTimers());

  it("recarga con la página abierta y pasa al día siguiente a medianoche", async () => {
    vi.useFakeTimers({ now: new Date("2026-12-21T22:58:00Z") }); // 23:58 en Madrid
    const pedido = simularApi(() => ({ trenes: [], tramos: [] }));
    const diasFinales = () => pedido.map(({ parametros }) => parametros.p_hasta);

    const { result, unmount } = renderHook(() => useBusqueda(SIN_FILTROS), { wrapper: crearEnvoltorio() });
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
    const pedido = simularApi(() => encontrado);
    const filtros = {
      numero: "3162",
      origen: MADRID,
      destino: SEVILLA,
      fechaDesde: new Date(2026, 1, 18),
      fechaHasta: new Date(2026, 1, 25),
      tipoServicio: "AVE",
    };

    const { result } = renderHook(() => useBusqueda(filtros), { wrapper: crearEnvoltorio() });

    await waitFor(() => expect(result.current.data).toEqual(encontrado));
    expect(pedido).toEqual([
      {
        recurso: "rpc/buscar_trenes",
        parametros: {
          p_desde: "2026-02-18",
          p_hasta: "2026-02-25",
          p_origen: MADRID.parada_id,
          p_destino: SEVILLA.parada_id,
          p_tipo: "AVE",
          p_numero: "3162",
        },
      },
    ]);
  });
});

describe("useDestinos", () => {
  it("solo pregunta si hay un origen", async () => {
    const pedido = simularApi(() => [SEVILLA.parada_id]);
    const { result, rerender } = renderHook((filtros) => useDestinos(filtros), {
      wrapper: crearEnvoltorio(),
      initialProps: SIN_FILTROS,
    });
    expect(pedido).toEqual([]);

    rerender({ ...SIN_FILTROS, origen: MADRID });

    await waitFor(() => expect(result.current.data).toEqual(new Set([SEVILLA.parada_id])));
    expect(pedido[0].parametros.p_origen).toBe(MADRID.parada_id);
  });
});

describe("useRutas", () => {
  it("junta los tipos que Renfe escribe de varias formas", async () => {
    const ruta = { origen_nombre: "Soria", destino_nombre: "Madrid" };
    simularApi(() => [
      { ...ruta, route_id: "1", tipo_servicio: "Regional" },
      { ...ruta, route_id: "2", tipo_servicio: "REGIONAL" },
    ]);

    const { result } = renderHook(() => useRutas(), { wrapper: crearEnvoltorio() });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(Array.from(result.current.data!.values(), (r) => r.tipo_servicio)).toEqual(["REGIONAL", "REGIONAL"]);
  });
});
