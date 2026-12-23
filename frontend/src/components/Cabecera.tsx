import { Moon, Sun } from "lucide-react";
import { cambiarTema } from "@/lib/tema";
import { Logo } from "./Logo";

export function Cabecera({ onQuitarFiltros }: { onQuitarFiltros: () => void }) {
  return (
    <header className="flex items-end justify-between gap-4 px-6 py-5 md:px-10">
      <div>
        <h1 className="text-[28px] font-bold leading-none tracking-[-0.04em]">
          <button onClick={onQuitarFiltros} title="Quitar los filtros">
            <Logo />
          </button>
        </h1>
        <p className="mt-1 text-xs uppercase text-muted-foreground sm:tracking-[0.2em]">
          Puntualidad ferroviaria · Datos Renfe
        </p>
      </div>
      <div className="flex items-center gap-5 text-sm text-muted-foreground">
        <a href="/metodologia" className="transition-colors hover:text-foreground">
          Metodología
        </a>
        <button
          onClick={cambiarTema}
          className="transition-colors hover:text-foreground"
          aria-label="Cambiar entre tema claro y oscuro"
        >
          <Sun className="hidden h-4 w-4 dark:block" />
          <Moon className="h-4 w-4 dark:hidden" />
        </button>
      </div>
    </header>
  );
}
