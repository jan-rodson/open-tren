import { useState } from "react";
import { FileDown, Loader2, Menu, X } from "lucide-react";
import { NavLink } from "@/components/NavLink";
import { Button } from "@/components/ui/button";

interface HeaderProps {
  onGeneratePdf?: () => void;
  pdfLoading?: boolean;
  totalTrains?: number;
}

export function Header({ onGeneratePdf, pdfLoading, totalTrains }: HeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <header className="px-6 md:px-10 py-5">
      <div className="flex items-end justify-between">
        {/* Left: Editorial branding */}
        <div className="flex items-end gap-6">
          <div>
            <h1
              className="text-[28px] font-bold tracking-[-0.04em] leading-none text-foreground"
              style={{ fontFamily: "'Space Grotesk', sans-serif" }}
            >
              open<span className="text-muted-foreground">tren</span>
            </h1>
            <p className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground mt-1">
              Puntualidad ferroviaria · Datos Renfe
            </p>
          </div>

          {/* Contextual stat */}
          {totalTrains !== undefined && totalTrains > 0 && (
            <div className="hidden sm:flex items-baseline gap-1.5 pb-0.5">
              <span className="text-lg font-semibold tracking-tight text-foreground" style={{ fontFamily: "'Space Grotesk', sans-serif" }}>
                {totalTrains.toLocaleString("es-ES")}
              </span>
              <span className="text-[10px] text-muted-foreground">circulaciones</span>
            </div>
          )}
        </div>

        {/* Right: Discrete nav + actions */}
        <div className="flex items-center gap-6">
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

      {/* Mobile menu */}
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
