import { FileDown, Loader2 } from "lucide-react";
import { NavLink } from "@/components/NavLink";
import { Button } from "@/components/ui/button";

interface HeaderProps {
  onGeneratePdf?: () => void;
  pdfLoading?: boolean;
}

export function Header({ onGeneratePdf, pdfLoading }: HeaderProps) {
  return (
    <header className="px-6 md:px-10 py-3">
      <div className="flex items-center justify-between">
        <div className="flex flex-col">
          <div className="flex items-center">
            <span className="text-2xl font-bold tracking-tight text-foreground">
              Open
            </span>
            <span
              className="text-2xl font-bold mx-1 text-primary select-none"
              style={{
                textShadow:
                  "0 0 8px hsl(var(--primary) / 0.6), 0 0 20px hsl(var(--primary) / 0.3)",
              }}
            >
              ·
            </span>
            <span className="text-2xl font-bold tracking-tight text-foreground">
              Tren
            </span>
          </div>
          <span className="text-[11px] text-muted-foreground leading-none">
            Puntualidad de la red ferroviaria española · Datos Renfe
          </span>
        </div>
        <div className="flex items-center gap-4">
          {onGeneratePdf && (
            <Button
              variant="ghost"
              size="sm"
              className="h-8 text-xs text-muted-foreground hover:text-foreground gap-1.5"
              onClick={onGeneratePdf}
              disabled={pdfLoading}
            >
              {pdfLoading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FileDown className="h-3.5 w-3.5" />
              )}
              Generar informe PDF
            </Button>
          )}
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
      </div>
    </header>
  );
}
