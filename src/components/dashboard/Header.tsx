import { Train } from "lucide-react";
import { NavLink } from "@/components/NavLink";

export function Header() {
  return (
    <header className="px-6 pt-8 pb-6 md:px-10">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary">
            <Train className="h-4 w-4 text-primary-foreground" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-foreground">OpenTren</h1>
            <p className="text-xs text-muted-foreground">Puntualidad ferroviaria</p>
          </div>
        </div>
        <nav className="hidden md:flex items-center gap-6">
          <NavLink
            to="/"
            className="text-xs font-medium uppercase tracking-widest text-muted-foreground hover:text-foreground transition-colors"
            activeClassName="text-foreground"
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/import"
            className="text-xs font-medium uppercase tracking-widest text-muted-foreground hover:text-foreground transition-colors"
            activeClassName="text-foreground"
          >
            Importar
          </NavLink>
        </nav>
      </div>
    </header>
  );
}
