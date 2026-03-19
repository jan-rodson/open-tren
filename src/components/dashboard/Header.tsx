import { useState } from "react";
import { FileDown, Loader2, Menu, X, Sun, Moon } from "lucide-react";
import { useTheme } from "next-themes";
import { NavLink } from "@/components/NavLink";
import { Button } from "@/components/ui/button";

interface HeaderProps {
  onGeneratePdf?: () => void;
  pdfLoading?: boolean;
  onResetFilters?: () => void;
}

export function Header({ onGeneratePdf, pdfLoading, onResetFilters }: HeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const { theme, setTheme } = useTheme();

  return (
    <header className="px-6 md:px-10 py-5">
      <div className="flex items-end justify-between">
        <div>
          <h1
            className="text-[28px] font-bold tracking-[-0.04em] leading-none text-foreground cursor-pointer"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
            onClick={onResetFilters}
          >
            open<span className="text-muted-foreground">tren</span>
          </h1>
          <p className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground mt-1">
            Puntualidad ferroviaria · Datos Renfe
          </p>
        </div>

        <div className="flex items-center gap-4 md:gap-6">
          <button
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            className="text-muted-foreground hover:text-foreground transition-colors"
            aria-label="Cambiar tema"
          >
            <Sun className="h-4 w-4 hidden dark:block" />
            <Moon className="h-4 w-4 block dark:hidden" />
          </button>

          {onGeneratePdf && (
            <Button
              variant="ghost"
              size="sm"
              className="h-7 text-[11px] text-muted-foreground hover:text-foreground gap-1.5 px-2"
              onClick={onGeneratePdf}
              disabled={pdfLoading}
            >
              {pdfLoading ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <FileDown className="h-3 w-3" />
              )}
              <span className="hidden sm:inline">PDF</span>
            </Button>
          )}
          <nav className="hidden md:flex items-center gap-6">
            <NavLink
              to="/"
              className="text-[11px] uppercase tracking-[0.1em] text-muted-foreground hover:text-foreground transition-colors"
              activeClassName="text-foreground"
            >
              Dashboard
            </NavLink>
            <NavLink
              to="/import"
              className="text-[11px] uppercase tracking-[0.1em] text-muted-foreground hover:text-foreground transition-colors"
              activeClassName="text-foreground"
            >
              Importar
            </NavLink>
          </nav>
          <button
            className="md:hidden text-muted-foreground hover:text-foreground"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-label="Menú"
          >
            {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <nav className="md:hidden flex flex-col gap-2 pt-4 pb-1">
          <NavLink
            to="/"
            className="text-[11px] uppercase tracking-[0.1em] text-muted-foreground hover:text-foreground transition-colors py-1"
            activeClassName="text-foreground"
            onClick={() => setMobileMenuOpen(false)}
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/import"
            className="text-[11px] uppercase tracking-[0.1em] text-muted-foreground hover:text-foreground transition-colors py-1"
            activeClassName="text-foreground"
            onClick={() => setMobileMenuOpen(false)}
          >
            Importar
          </NavLink>
        </nav>
      )}
    </header>
  );
}
