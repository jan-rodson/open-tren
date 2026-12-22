import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { computeFields } from "@/lib/train-utils";
import { circulacion } from "@/test/datos";
import { TrainsTable } from "./TrainsTable";

const AHORA = new Date("2026-12-21T12:00:00Z");

const trenes = (total: number) =>
  Array.from({ length: total }, (_, i) =>
    computeFields(circulacion({ trip_id: `t${i}`, codigo_tren: `T${i}` }), AHORA),
  );

describe("TrainsTable", () => {
  it("vuelve a una página con datos cuando un filtro reduce los resultados", () => {
    const { rerender } = render(<TrainsTable data={trenes(100)} isLoading={false} />, { wrapper: MemoryRouter });
    fireEvent.click(screen.getByLabelText("Última página"));
    expect(screen.getByText(/5 \/ 5/)).toBeInTheDocument();

    rerender(<TrainsTable data={trenes(25)} isLoading={false} />);
    expect(screen.getByText(/2 \/ 2/)).toBeInTheDocument();
    expect(screen.getAllByRole("row")).toHaveLength(1 + 5);

    rerender(<TrainsTable data={trenes(3)} isLoading={false} />);
    expect(screen.getAllByRole("row")).toHaveLength(1 + 3);
  });

  it("marca como programado un tren que aún no ha salido", () => {
    const futuro = computeFields(circulacion({ fecha: "2026-12-24" }), AHORA);

    render(<TrainsTable data={[futuro]} isLoading={false} />, { wrapper: MemoryRouter });

    expect(screen.getByText("Programado")).toBeInTheDocument();
  });

  it("marca como cancelado un tren cancelado, haya pasado o no su salida", () => {
    const cancelados = [
      computeFields(circulacion({ trip_id: "a", cancelado: true }), AHORA),
      computeFields(circulacion({ trip_id: "b", cancelado: true, fecha: "2026-12-24" }), AHORA),
    ];

    render(<TrainsTable data={cancelados} isLoading={false} />, { wrapper: MemoryRouter });

    expect(screen.getAllByText("Cancelado")).toHaveLength(2);
    expect(screen.queryByText("Programado")).not.toBeInTheDocument();
  });

  it("enlaza cada tren con su recorrido en el mapa", () => {
    render(<TrainsTable data={trenes(1)} isLoading={false} />, { wrapper: MemoryRouter });

    expect(screen.getByRole("link", { name: "T0" })).toHaveAttribute("href", "/mapa?tren=T0&fecha=2026-12-21");
  });
});
