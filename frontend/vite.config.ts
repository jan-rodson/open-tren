import { readFileSync } from "node:fs";
import path from "node:path";
import react from "@vitejs/plugin-react";
import { marked } from "marked";
import tailwindcss from "tailwindcss";
import { defineConfig } from "vitest/config";

const ruta = (archivo: string) => path.resolve(import.meta.dirname, archivo);

/** Pone en `metodologia.html` su texto, que también se sirve tal cual en `/metodologia.md`. */
const metodologia = {
  name: "metodologia",
  transformIndexHtml: (html: string) =>
    html.replace("<!-- metodologia.md -->", () =>
      marked
        .parse(readFileSync(ruta("public/metodologia.md"), "utf8"), { async: false })
        // Que el % no se quede solo en la línea siguiente.
        .replaceAll(" %", "&nbsp;%"),
    ),
};

export default defineConfig({
  plugins: [react(), metodologia],
  css: { postcss: { plugins: [tailwindcss] } },
  build: { rolldownOptions: { input: [ruta("index.html"), ruta("metodologia.html")] } },
  resolve: { alias: { "@": ruta("src") } },
  // En desarrollo, los datos son los del stack en marcha (`make up`).
  server: { proxy: { "^/(rest|consulta|mcp|grafico)": "http://localhost:8080" } },
  test: {
    environment: "jsdom",
    // Zona fija: los errores de fechas no se ven en UTC, que es la de la CI.
    env: { TZ: "Europe/Madrid" },
    setupFiles: "src/test/setup.ts",
    unstubGlobals: true,
  },
});
