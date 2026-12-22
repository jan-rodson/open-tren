import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("@/hooks/use-train-data", () => ({
  useRutas: () => ({ data: [] }),
  useCirculaciones: () => ({ data: [], isLoading: true, isError: false, dataUpdatedAt: 0 }),
}));

vi.mock("@/components/mapa/SeccionMapa", () => ({ default: () => null }));

vi.stubGlobal(
  "ResizeObserver",
  class {
    observe() {}
    unobserve() {}
    disconnect() {}
  },
);

describe("App", () => {
  afterEach(() => window.history.pushState({}, "", "/"));

  it("sirve el dashboard en la raíz", () => {
    render(<App />);

    expect(screen.getByText("Trenes ya salidos")).toBeInTheDocument();
  });

  it("sirve la página 404 en una ruta desconocida", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    window.history.pushState({}, "", "/no-existe");

    render(<App />);

    expect(screen.getByText("404")).toBeInTheDocument();
  });
});
