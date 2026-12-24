import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReactNode } from "react";
import { vi } from "vitest";

/**
 * API de mentira. `responder` recibe el recurso y sus parámetros y da las filas, o lanza un error.
 *
 * Devuelve lo que se ha pedido, para comprobarlo.
 */
export function simularApi(responder: (recurso: string, parametros: Record<string, string>) => unknown) {
  const pedido: { recurso: string; parametros: Record<string, string> }[] = [];
  vi.stubGlobal("fetch", async (direccion: string) => {
    const { pathname, searchParams } = new URL(direccion, "http://web");
    const peticion = {
      recurso: pathname.replace("/rest/v1/", ""),
      parametros: Object.fromEntries(searchParams),
    };
    pedido.push(peticion);
    return Response.json(responder(peticion.recurso, peticion.parametros));
  });
  return pedido;
}

/** Caché de consultas para probar un hook, sin reintentos. */
export function crearEnvoltorio() {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
  );
}
