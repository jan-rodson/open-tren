import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import Graficos from "./Graficos";

it("sin trenes lo dice, en vez de dibujar ejes vacíos", () => {
  render(<Graficos trenes={[]} />);

  expect(screen.getByText(/No hay retrasos conocidos/)).toBeInTheDocument();
  expect(screen.queryByRole("figure")).not.toBeInTheDocument();
});
