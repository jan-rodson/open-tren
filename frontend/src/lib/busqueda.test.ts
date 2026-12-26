import { describe, expect, it } from "vitest";
import { Parada } from "@/tipos";
import { buscarParadas, limpiarNumero } from "./busqueda";

const paradas: Parada[] = [
  "Vilafranca de Córdoba",
  "Madrid-Atocha Cercanías",
  "Madrid-Puerta de Atocha-Almudena Grandes",
  "Córdoba-Julio Anguita",
  "Madrid-Chamartín-Clara Campoamor",
].map((nombre, i) => ({ parada_id: String(i), nombre, latitud: 0, longitud: 0 }));

const nombres = (texto: string) => buscarParadas(paradas, texto).map((p) => p.nombre);

describe("buscarParadas", () => {
  it("no distingue tildes ni mayúsculas y pone antes las que empiezan por lo escrito", () => {
    expect(nombres("cordoba")).toEqual(["Córdoba-Julio Anguita", "Vilafranca de Córdoba"]);
  });

  it("admite palabras sueltas en cualquier orden", () => {
    expect(nombres("puerta madrid")).toEqual(["Madrid-Puerta de Atocha-Almudena Grandes"]);
  });

  it("pone Atocha Cercanías detrás de Puerta de Atocha, la de los AVE", () => {
    expect(nombres("atocha")).toEqual(["Madrid-Puerta de Atocha-Almudena Grandes", "Madrid-Atocha Cercanías"]);
  });

  it("sin texto las da todas por orden alfabético", () => {
    expect(nombres(" ")).toHaveLength(5);
    expect(nombres("")[0]).toBe("Córdoba-Julio Anguita");
  });
});

describe("limpiarNumero", () => {
  it.each([
    ["AVE 03162", "03162"],
    ["3162", "3162"],
    ["alvia", ""],
  ])("%s -> «%s»", (texto, numero) => {
    expect(limpiarNumero(texto)).toBe(numero);
  });
});
