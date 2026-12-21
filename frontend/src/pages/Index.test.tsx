import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { circulacion } from "@/test/datos";
import Index from "./Index";

const consulta = vi.hoisted(() => ({ actual: {} as Record<string, unknown> }));

vi.mock("@/hooks/use-train-data", () => ({
  useRutas: () => ({ data: [] }),
  useCirculaciones: () => consulta.actual,
}));

/** Valor que muestra la tarjeta KPI con esa etiqueta. */
const kpi = (etiqueta: string) => screen.getByText(etiqueta).previousElementSibling?.textContent;

describe("Index", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
  });

  it("no cuenta los trenes que aún no han salido en las métricas", () => {
    consulta.actual = {
      data: [
        circulacion({ trip_id: "a", delay_segundos: 600 }),
        circulacion({ trip_id: "b" }),
        circulacion({ trip_id: "c", hora_salida: "20:00:00", hora_llegada: "22:00:00" }),
        circulacion({ trip_id: "d", fecha: "2026-12-24" }),
      ],
      isLoading: false,
      isError: false,
      dataUpdatedAt: Date.parse("2026-12-21T12:00:00Z"),
    };

    render(<Index />, { wrapper: MemoryRouter });

    expect(kpi("Trenes ya salidos")).toBe("2");
    expect(kpi("% con retraso")).toBe("50.0%");
    expect(screen.getAllByText("Programado")).toHaveLength(2);
  });

  it("muestra el error en vez de decir que no hay datos", () => {
    consulta.actual = { data: undefined, isLoading: false, isError: true, dataUpdatedAt: 0 };

    render(<Index />, { wrapper: MemoryRouter });

    expect(screen.getByRole("alert")).toHaveTextContent("No se han podido cargar los datos");
    expect(screen.queryByText(/No hay datos que coincidan/)).not.toBeInTheDocument();
  });
});
