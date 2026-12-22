import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("@/hooks/use-train-data", () => ({
  useRutas: () => ({ data: [] }),
  useParadas: () => ({ data: [] }),
  useDestinos: () => ({ data: undefined }),
  useBusqueda: () => ({ data: undefined, isLoading: true, isError: false, dataUpdatedAt: 0 }),
}));

vi.mock("@/components/mapa/SeccionMapa", () => ({ default: () => null }));

describe("App", () => {
  afterEach(() => window.history.pushState({}, "", "/"));

  it("sirve el dashboard en la raíz", () => {
    render(<App />);

    expect(screen.getByText("Trenes con datos")).toBeInTheDocument();
  });

  it("sirve la página 404 en una ruta desconocida", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    window.history.pushState({}, "", "/no-existe");

    render(<App />);

    expect(screen.getByText("404")).toBeInTheDocument();
  });
});
