import { renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { crearEnvoltorio, simularApi } from "@/test/api";
import { circulacion } from "@/test/datos";
import { Circulacion } from "@/tipos";
import { useDetalleTren, useTrazados } from "./use-mapa";

const TREN = { codigo_tren: "001901", fecha: "2026-12-21" };

/** API con estas circulaciones y ningún horario ni observación. */
const simularCirculaciones = (circulaciones: Circulacion[]) =>
  simularApi((recurso, { codigo_tren, principal }) =>
    recurso === "circulaciones"
      ? circulaciones.filter((c) =>
          codigo_tren ? codigo_tren === `eq.${c.codigo_tren}` : principal === `eq.${c.principal}`,
        )
      : [],
  );

const detalleDe = async (codigo_tren: string) => {
  const { result } = renderHook(() => useDetalleTren({ ...TREN, codigo_tren }), { wrapper: crearEnvoltorio() });
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  return result.current.data;
};

describe("useDetalleTren", () => {
  it("pide cada tabla por código y fecha", async () => {
    const pedido = simularCirculaciones([]);

    expect(await detalleDe("001901")).toEqual({
      circulacion: null,
      otrosNumeros: [],
      horarios: [],
      observaciones: [],
    });
    expect(pedido.map(({ recurso }) => recurso)).toEqual([
      "circulaciones",
      "circulaciones",
      "horarios",
      "observaciones",
    ]);
    for (const { parametros } of pedido) {
      expect(parametros.codigo_tren ?? parametros.principal).toBe("eq.001901");
      expect(parametros.fecha).toBe("eq.2026-12-21");
    }
  });

  it("con otro de sus números abre el tren principal", async () => {
    const principal = circulacion();
    const secundario = circulacion({ codigo_tren: "342621", principal: "001901" });
    const pedido = simularCirculaciones([principal, secundario]);

    expect(await detalleDe("342621")).toMatchObject({ circulacion: principal, otrosNumeros: [secundario] });
    expect(pedido.find(({ recurso }) => recurso === "horarios")?.parametros.codigo_tren).toBe("eq.001901");
  });

  it("falla si falla alguna de las consultas", async () => {
    simularApi((recurso) => {
      if (recurso === "observaciones") throw new Error("sin conexión");
      return [];
    });

    const { result } = renderHook(() => useDetalleTren(TREN), { wrapper: crearEnvoltorio() });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });

  it("no pide nada sin un tren elegido", () => {
    const pedido = simularApi(() => []);

    renderHook(() => useDetalleTren(null), { wrapper: crearEnvoltorio() });

    expect(pedido).toEqual([]);
  });
});

describe("useTrazados", () => {
  it("lee los tramos del archivo publicado", async () => {
    vi.stubGlobal("fetch", async () => Response.json({ tramos: { "1-2": "abc" } }));

    const { result } = renderHook(() => useTrazados(), { wrapper: crearEnvoltorio() });

    await waitFor(() => expect(result.current.data).toEqual({ "1-2": "abc" }));
  });
});
