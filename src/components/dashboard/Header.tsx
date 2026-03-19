import { Train } from "lucide-react";
import { NavLink } from "@/components/NavLink";

export function Header() {
  return (
    <header className="px-8 py-8 md:px-12 md:py-10">
      <div className="flex items-end justify-between">
        <div>
          <div className="flex items-center gap-3 mb-1">
            <Train className="h-5 w-5 text-primary" />
            <span className="text-xs font-medium uppercase tracking-[0.2em] text-muted-foreground">
              Análisis ferroviario
            </span>
          </div>
          <h1 className="text-4xl md:text-5xl font-bold text-foreground leading-tight">
            OpenTren
          </h1>
          <p className="mt-2 text-base text-muted-foreground max-w-md">
            Puntualidad de la red ferroviaria española
          </p>
        </div>
        <div className="hidden md:flex items-center gap-8">
          <NavLink
            to="/"
            className="text-sm tracking-wide text-muted-foreground hover:text-foreground transition-colors"
            activeClassName="text-foreground font-medium"
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/import"
            className="text-sm tracking-wide text-muted-foreground hover:text-foreground transition-colors"
            activeClassName="text-foreground font-medium"
          >
            Importar datos
          </NavLink>
        </div>
      </div>
      <div className="mt-8 h-px bg-border" />
    </header>
  );
}
