import { describe, expect, it } from "vitest";
import { circulacion, viaje } from "@/test/datos";
import { TrenMedido, Viaje } from "@/tipos";
import { distribucion, evolucion, fiabilidadRutas, retrasoPorTipo } from "./graficos";
import { completar } from "./trenes";

const RUTA = circulacion().ruta!;
const tren = (minutos: number, tipo_servicio = "AVE", campos: Partial<Viaje> = {}) =>
  completar(viaje({ delay_segundos: minutos * 60, ...campos }), { ...RUTA, tipo_servicio }, new Date()) as TrenMedido;

describe("retrasoPorTipo", () => {
  it("pone primero el tipo que más se retrasa", () => {
    expect(retrasoPorTipo([tren(2), tren(4), tren(10, "ALVIA")])).toEqual([
      { tipo: "ALVIA", retraso: 10 },
      { tipo: "AVE", retraso: 3 },
    ]);
  });
});

describe("evolucion", () => {
  it("deja a la vista los días sin datos", () => {
    const trenes = [tren(6, "AVE", { fecha: "2026-03-13" }), tren(4, "MD", { fecha: "2026-03-15" })];

    expect(evolucion(trenes)).toEqual([
      { fecha: "2026-03-13", retraso: { AVE: 6 } },
      { fecha: "2026-03-14", retraso: {} },
      { fecha: "2026-03-15", retraso: { MD: 4 } },
    ]);
  });
});

describe("distribucion", () => {
  it("reparte los trenes por franjas, también las vacías", () => {
    const intervalos = distribucion([...[-3, 0, 4, 14, 60, 500].map((m) => tren(m)), tren(35, "MD")]);

    expect(intervalos.map(({ nombre, total }) => `${nombre}: ${total}`)).toEqual([
      "Menos de 5: 3",
      "5–14: 1",
      "15–29: 0",
      "30–59: 1",
      "60 o más: 2",
    ]);
    expect(intervalos[3].trenes).toEqual({ MD: 1 });
  });
});

describe("fiabilidadRutas", () => {
  it("junta los trenes de la misma ruta y mide solo los que van tarde", () => {
    // El viaje de prueba dura dos horas: 12 minutos son un 10 %.
    const trenes = [tren(12), tren(2), tren(24), tren(0, "ALVIA")];

    expect(fiabilidadRutas(trenes)).toMatchObject([
      { tipo: "AVE", total: 3, tarde: 2, porcentaje: 15 },
      { tipo: "ALVIA", total: 1, tarde: 0, porcentaje: 0 },
    ]);
  });
});
