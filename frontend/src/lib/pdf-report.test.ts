import { describe, expect, it } from "vitest";
import { circulacion, viaje } from "@/test/datos";
import { buildNarrative } from "./pdf-report";
import { computeFields } from "./train-utils";

const AHORA = new Date("2026-12-21T12:00:00Z");
const { rutas } = circulacion();

describe("buildNarrative", () => {
  it("no afirma que los trenes hayan llegado", () => {
    const datos = [viaje({ delay_segundos: 600 }), viaje()].map((v) => computeFields(v, rutas, AHORA));

    const texto = buildNarrative(datos, 0);

    expect(texto).toContain("De las 2 circulaciones con datos, 1 (50.0%)");
    expect(texto).not.toContain("llegaron");
    expect(texto).not.toContain("cancelados");
  });

  it("explica que no hay datos", () => {
    expect(buildNarrative([], 0)).toContain("No hay trenes con datos");
  });

  it("menciona los cancelados aparte, también si no ha salido ninguno", () => {
    const datos = [computeFields(viaje(), rutas, AHORA)];

    expect(buildNarrative(datos, 3)).toContain("Trenes cancelados: 3.");
    expect(buildNarrative([], 3)).toContain("Trenes cancelados: 3.");
  });
});
