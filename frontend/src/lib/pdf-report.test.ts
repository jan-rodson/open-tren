import { describe, expect, it } from "vitest";
import { circulacion } from "@/test/datos";
import { buildNarrative } from "./pdf-report";
import { computeFields } from "./train-utils";

const AHORA = new Date("2026-12-21T12:00:00Z");

describe("buildNarrative", () => {
  it("no afirma que los trenes hayan llegado", () => {
    const datos = [circulacion({ delay_segundos: 600 }), circulacion()].map((c) => computeFields(c, AHORA));

    const texto = buildNarrative(datos);

    expect(texto).toContain("De las 2 circulaciones que ya han salido, 1 (50.0%)");
    expect(texto).not.toContain("llegaron");
  });

  it("explica que no hay datos", () => {
    expect(buildNarrative([])).toContain("No hay trenes que ya hayan salido");
  });
});
