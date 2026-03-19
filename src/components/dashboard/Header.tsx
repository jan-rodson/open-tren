import { Train, FileDown, Loader2 } from "lucide-react";
import { NavLink } from "@/components/NavLink";
import { Button } from "@/components/ui/button";

interface HeaderProps {
  onGeneratePdf?: () => void;
  pdfLoading?: boolean;
}

export function Header({ onGeneratePdf, pdfLoading }: HeaderProps) {
  return (
    <header className="px-6 py-5 md:px-10">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <Train className="h-5 w-5 text-foreground" />
          <span className="text-base font-semibold tracking-tight text-foreground">OpenTren</span>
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
              {pdfLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileDown className="h-3.5 w-3.5" />}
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
