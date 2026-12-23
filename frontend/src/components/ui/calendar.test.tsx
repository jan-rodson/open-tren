import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import type { DateRange } from "react-day-picker";
import { expect, test, vi } from "vitest";
import { Calendar } from "./calendar";

test("el primer clic deja el periodo abierto y el segundo lo cierra", () => {
  // Given: el calendario de los filtros, en marzo de 2026
  const alElegir = vi.fn();
  const Filtro = () => {
    const [rango, setRango] = useState<DateRange>();
    alElegir(rango);
    return <Calendar mode="range" defaultMonth={new Date(2026, 2)} selected={rango} onSelect={setRango} resetOnSelect />;
  };
  render(<Filtro />);

  // When / Then: se eligen dos días
  fireEvent.click(screen.getByRole("button", { name: /\b1 de marzo de 2026/ }));
  expect(alElegir).toHaveBeenLastCalledWith({ from: new Date(2026, 2, 1), to: undefined });
  fireEvent.click(screen.getByRole("button", { name: /13 de marzo de 2026/ }));
  expect(alElegir).toHaveBeenLastCalledWith({ from: new Date(2026, 2, 1), to: new Date(2026, 2, 13) });
});
