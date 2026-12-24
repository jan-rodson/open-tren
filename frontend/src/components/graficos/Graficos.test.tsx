import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { completar } from "@/lib/trenes";
import { circulacion, viaje } from "@/test/datos";
import { TrenMedido } from "@/tipos";
import Graficos from "./Graficos";

const tren = (fecha: string, minutos: number) =>
  completar(viaje({ fecha, delay_segundos: minutos * 60 }), circulacion().ruta, new Date()) as TrenMedido;

it("sin trenes lo dice, en vez de dibujar ejes vacíos", () => {
  render(<Graficos trenes={[]} />);

  expect(screen.getByText(/no ha llegado ningún tren con datos/)).toBeInTheDocument();
  expect(screen.queryByRole("figure")).not.toBeInTheDocument();
});

it("da en una tabla lo que dibuja cada gráfico", () => {
  // El viaje de prueba dura dos horas: 12 minutos son un 10 %.
  render(<Graficos trenes={[tren("2026-12-21", 12), tren("2026-12-23", -3)]} />);

  const tablas = screen
    .getAllByRole<HTMLTableElement>("table")
    .map((tabla) => Array.from(tabla.rows, (fila) => Array.from(fila.cells, (celda) => celda.textContent).join(" | ")));
  expect(tablas).toEqual([
    ["Ruta | Tipo | Trenes | Con 5 min o más | Retraso medio de esos, en % del viaje", "Madrid → Sevilla | AVE | 2 | 1 | 10%"],
    ["Tipo de servicio | Retraso medio (min)", "AVE | 4,5"],
    [
      "Retraso (min) | Trenes | AVE",
      "Menos de 5 | 1 | 1",
      "5–14 | 1 | 1",
      "15–29 | 0 | 0",
      "30–59 | 0 | 0",
      "60 o más | 0 | 0",
    ],
    ["Día | AVE (min)", "21/12/2026 | 12", "22/12/2026 | —", "23/12/2026 | -3"],
  ]);
});
