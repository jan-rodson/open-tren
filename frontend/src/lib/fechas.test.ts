import { describe, expect, it } from "vitest";
import { fechaLocalISO, instanteMadrid, rangoConsulta, textoPeriodo } from "./fechas";

const AHORA = new Date("2026-12-21T12:00:00Z");

describe("fechaLocalISO", () => {
  it("conserva el día elegido en invierno y en verano", () => {
    // Los tests corren en Europe/Madrid (vitest.config.ts): medianoche local es el día anterior en UTC.
    const invierno = new Date(2026, 11, 21);
    expect(invierno.toISOString().slice(0, 10)).toBe("2026-12-20");

    expect(fechaLocalISO(invierno)).toBe("2026-12-21");
    expect(fechaLocalISO(new Date(2026, 6, 1))).toBe("2026-07-01");
  });
});

describe("instanteMadrid", () => {
  it("convierte a hora de Madrid y cambia de día cuando toca", () => {
    expect(instanteMadrid(new Date("2026-12-21T23:30:05Z"))).toBe("2026-12-22T00:30:05");
    expect(instanteMadrid(new Date("2026-07-01T10:00:00Z"))).toBe("2026-07-01T12:00:00");
  });
});

describe("rangoConsulta", () => {
  it("sin fechas abarca los últimos 30 días y acaba hoy, sin los viajes futuros", () => {
    expect(rangoConsulta({ fechaDesde: undefined, fechaHasta: undefined }, AHORA)).toEqual({
      desde: "2026-11-22",
      hasta: "2026-12-21",
    });
  });

  it("respeta los dos extremos elegidos", () => {
    const rango = { fechaDesde: new Date(2026, 11, 20), fechaHasta: new Date(2026, 11, 25) };
    expect(rangoConsulta(rango, AHORA)).toEqual({ desde: "2026-12-20", hasta: "2026-12-25" });
  });

  it("con solo una fecha inicial futura consulta ese día", () => {
    expect(rangoConsulta({ fechaDesde: new Date(2026, 11, 24), fechaHasta: undefined }, AHORA)).toEqual({
      desde: "2026-12-24",
      hasta: "2026-12-24",
    });
  });
});

describe("textoPeriodo", () => {
  const dia = (n: number) => new Date(2026, 1, n);

  it.each([
    [undefined, undefined, "Últimos 30 días"],
    [dia(18), undefined, "Desde 18 feb 2026"],
    [dia(18), dia(18), "18 feb 2026"],
    [dia(18), dia(25), "18 feb – 25 feb 2026"],
  ])("%s a %s: %s", (fechaDesde, fechaHasta, esperado) => {
    expect(textoPeriodo({ fechaDesde, fechaHasta })).toBe(esperado);
  });
});
