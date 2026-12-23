import { describe, expect, it, vi } from "vitest";
import { simularApi } from "@/test/api";
import { leer, leerTodas } from "./api";

describe("leer", () => {
  it("no envía los parámetros sin valor", async () => {
    const pedido = simularApi(() => []);

    await leer("rpc/buscar_trenes", { p_desde: "2026-12-21", p_origen: undefined, p_numero: null });

    expect(pedido).toEqual([{ recurso: "rpc/buscar_trenes", parametros: { p_desde: "2026-12-21" } }]);
  });

  it("falla si la API responde con un error", async () => {
    vi.stubGlobal("fetch", async () => new Response("{}", { status: 429 }));

    await expect(leer("rutas", {})).rejects.toThrow("429");
  });
});

describe("leerTodas", () => {
  it("pide páginas hasta que una no viene llena", async () => {
    const filas = Array.from({ length: 2500 }, (_, i) => i);
    const pedido = simularApi((_, { offset, limit }) => filas.slice(+offset, +offset + +limit));

    expect(await leerTodas("paradas", { order: "parada_id" })).toEqual(filas);
    expect(pedido.map(({ parametros }) => parametros.offset)).toEqual(["0", "1000", "2000"]);
  });
});
