import { describe, expect, it } from "vitest";
import { circulacion, SIN_FILTROS, viaje } from "@/test/datos";
import { clasificar, computeFields, esBusqueda, hayFiltros } from "./train-utils";

const AHORA = new Date("2026-12-21T12:00:00Z");
const { rutas } = circulacion();

describe("computeFields", () => {
  it.each([
    ["en un trayecto de dos horas", {}, 10],
    ["que cruza la medianoche", { salida: "2026-12-21T22:50:00Z", llegada: "2026-12-21T23:52:00Z" }, 19.4],
    ["sin dividir por cero", { llegada: "2026-12-21T09:00:00+00:00" }, 0],
  ])("calcula el retraso %s", (_caso, horas, porcentaje) => {
    const c = computeFields(viaje({ delay_segundos: 720, ...horas }), rutas, AHORA);

    expect(c.delay_minutos).toBe(12);
    expect(c.delay_pct_trayecto).toBe(porcentaje);
  });

  it.each([
    ["2026-12-21T12:00:00+00:00", true],
    ["2026-12-21T12:01:00+00:00", false],
  ])("con salida %s, ha salido: %s", (salida, esperado) => {
    expect(computeFields(viaje({ salida }), rutas, AHORA).ha_salido).toBe(esperado);
  });
});

describe("ha_llegado", () => {
  it.each([
    [0, true],
    [3600, false], // iba a llegar a las 11:00 y ahora son las 11:30
  ])("con %s segundos de retraso: %s", (delay_segundos, esperado) => {
    const ahora = new Date("2026-12-21T11:30:00Z");

    expect(computeFields(viaje({ delay_segundos }), rutas, ahora).ha_llegado).toBe(esperado);
  });
});

describe("clasificar", () => {
  it("solo mide los trenes con datos que ya han salido", () => {
    const trenes = [
      viaje({ codigo_tren: "medido" }),
      viaje({ codigo_tren: "sin-datos", delay_segundos: null }),
      viaje({ codigo_tren: "sale-luego", salida: "2026-12-21T22:00:00Z" }),
      viaje({ codigo_tren: "cancelado", cancelado: true, delay_segundos: null }),
    ].map((v) => computeFields(v, rutas, AHORA));

    const { medidos, cancelados } = clasificar(trenes);

    expect(medidos.map((c) => c.codigo_tren)).toEqual(["medido"]);
    expect(cancelados.map((c) => c.codigo_tren)).toEqual(["cancelado"]);
  });
});

describe("filtros", () => {
  it("el tipo filtra, pero no busca un tren concreto", () => {
    const porTipo = { ...SIN_FILTROS, tipoServicio: "AVE" };
    const porNumero = { ...SIN_FILTROS, numero: "3162" };

    expect([SIN_FILTROS, porTipo, porNumero].map(hayFiltros)).toEqual([false, true, true]);
    expect([SIN_FILTROS, porTipo, porNumero].map(esBusqueda)).toEqual([false, false, true]);
  });
});
