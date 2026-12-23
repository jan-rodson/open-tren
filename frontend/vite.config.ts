import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  // En desarrollo, los datos son los del stack en marcha (`make up`).
  server: { proxy: { "/rest": "http://localhost:8080" } },
  test: {
    environment: "jsdom",
    // Zona fija: los errores de fechas no se ven en UTC, que es la de la CI.
    env: { TZ: "Europe/Madrid" },
    setupFiles: "src/test/setup.ts",
    unstubGlobals: true,
  },
});
