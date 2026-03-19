import { Train } from "lucide-react";
import { NavLink } from "@/components/NavLink";

export function Header() {
  return (
    <header className="px-6 py-5 md:px-10">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <Train className="h-5 w-5 text-foreground" />
          <span className="text-base font-semibold tracking-tight text-foreground">OpenTren</span>
        </div>
        <nav className="hidden md:flex items-center gap-8">
          <NavLink
            to="/"
            className="text-sm text-muted-foreground hover:text-foreground transition-colors"
            activeClassName="text-foreground"
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/import"
            className="text-sm text-muted-foreground hover:text-foreground transition-colors"
            activeClassName="text-foreground"
          >
            Importar
          </NavLink>
        </nav>
      </div>
    </header>
  );
}
