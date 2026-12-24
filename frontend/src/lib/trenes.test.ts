import { describe, expect, it } from "vitest";
import { circulacion, SIN_FILTROS, viaje } from "@/test/datos";
import { TrenMedido, Viaje } from "@/tipos";
import { clasificar, completar, esBusqueda, franja, hayFiltros, mediana, porcentajeTrayecto, vaTarde } from "./trenes";

const AHORA = new Date("2026-12-21T12:00:00Z");
const { ruta } = circulacion();
const medido = (campos: Partial<Viaje>) => completar(viaje(campos), ruta, AHORA) as TrenMedido;

describe("completar", () => {
  it.each([
    ["2026-12-21T12:00:00+00:00", true],
    ["2026-12-21T12:01:00+00:00", false],
  ])("con salida %s, ha salido: %s", (salida, esperado) => {
    expect(completar(viaje({ salida }), ruta, AHORA).ha_salido).toBe(esperado);
  });

  it.each([
    [0, true],
    [3600, false], // iba a llegar a las 11:00 y ahora son las 11:30
  ])("con %s segundos de retraso, ha llegado: %s", (delay_segundos, esperado) => {
    const ahora = new Date("2026-12-21T11:30:00Z");

    expect(completar(viaje({ delay_segundos }), ruta, ahora).ha_llegado).toBe(esperado);
  });
});

describe("porcentajeTrayecto", () => {
  it.each([
    ["en un trayecto de dos horas", {}, 10],
    ["que cruza la medianoche", { salida: "2026-12-21T22:50:00Z", llegada: "2026-12-21T23:52:00Z" }, 19.35],
    ["sin dividir por cero", { llegada: "2026-12-21T09:00:00+00:00" }, 0],
  ])("compara el retraso con lo que dura el viaje %s", (_caso, horas, porcentaje) => {
    expect(porcentajeTrayecto(medido({ delay_segundos: 720, ...horas }))).toBeCloseTo(porcentaje, 1);
  });
});

describe("vaTarde", () => {
  it.each([
    [-300, false],
    [240, false],
    [300, true],
  ])("con %s segundos: %s", (delay_segundos, esperado) => {
    expect(vaTarde(medido({ delay_segundos }))).toBe(esperado);
  });
});

describe("franja", () => {
  it("cambia en los minutos del informe de Renfe", () => {
    expect([-10, 4, 5, 14, 15, 29, 30, 59, 60, 500].map(franja)).toEqual([0, 0, 1, 1, 2, 2, 3, 3, 4, 4]);
  });
});

describe("mediana", () => {
  it.each([
    [[10, 2, 9], 9],
    [[10, 2, 9, 4], 6.5],
  ])("de %j es %s", (valores, esperado) => {
    expect(mediana(valores)).toBe(esperado);
  });
});

describe("clasificar", () => {
  it("solo mide los trenes con datos que ya han llegado", () => {
    const trenes = [
      viaje({ codigo_tren: "medido" }),
      viaje({ codigo_tren: "sin-datos", delay_segundos: null }),
      viaje({ codigo_tren: "en-marcha", delay_segundos: 7200 }), // debía llegar hace una hora
      viaje({ codigo_tren: "cancelado", cancelado: true, delay_segundos: null }),
    ].map((v) => completar(v, ruta, AHORA));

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
