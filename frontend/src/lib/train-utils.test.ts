import { describe, expect, it } from "vitest";
import { circulacion } from "@/test/datos";
import { clasificar, computeFields, haSalido } from "./train-utils";

const AHORA = new Date("2026-12-21T12:00:00Z"); // 13:00 en Madrid

describe("computeFields", () => {
  it("calcula la duración de un trayecto que cruza la medianoche", () => {
    const c = computeFields(
      circulacion({ hora_salida: "23:50:00", hora_llegada: "00:52:00", delay_segundos: 600 }),
      AHORA,
    );

    expect(c.tiempo_trayecto_minutos).toBe(62);
    expect(c.delay_pct_trayecto).toBe(16.1);
  });

  it("calcula un trayecto diurno", () => {
    const c = computeFields(circulacion({ delay_segundos: 720 }), AHORA);

    expect(c.tiempo_trayecto_minutos).toBe(120);
    expect(c.delay_minutos).toBe(12);
    expect(c.delay_pct_trayecto).toBe(10);
  });

  it("no divide por cero si salida y llegada coinciden", () => {
    const c = computeFields(circulacion({ hora_llegada: "10:00:00", delay_segundos: 600 }), AHORA);

    expect(c.delay_pct_trayecto).toBe(0);
  });
});

describe("haSalido", () => {
  it.each([
    ["2026-12-21", "13:00:00", true],
    ["2026-12-21", "13:01:00", false],
    ["2026-12-20", "23:00:00", true],
    ["2026-12-22", "08:00:00", false],
  ])("%s %s -> %s", (fecha, hora_salida, esperado) => {
    expect(haSalido({ fecha, hora_salida }, AHORA)).toBe(esperado);
  });
});

describe("clasificar", () => {
  it("solo mide los trenes con datos que ya han salido", () => {
    const trenes = [
      circulacion({ trip_id: "medido" }),
      circulacion({ trip_id: "sin-datos", con_datos: false }),
      circulacion({ trip_id: "sale-luego", hora_salida: "23:00:00" }),
      circulacion({ trip_id: "cancelado", cancelado: true }),
    ].map((c) => computeFields(c, new Date("2026-12-21T12:00:00Z")));

    const { medidos, cancelados } = clasificar(trenes);

    expect(medidos.map((c) => c.trip_id)).toEqual(["medido"]);
    expect(cancelados.map((c) => c.trip_id)).toEqual(["cancelado"]);
  });
});
