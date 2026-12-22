import { Sun, Moon } from "lucide-react";
import { useTheme } from "next-themes";

interface HeaderProps {
  onResetFilters?: () => void;
}

export function Header({ onResetFilters }: HeaderProps) {
  const { theme, setTheme } = useTheme();

  return (
    <header className="flex items-end justify-between px-6 md:px-10 py-5">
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

      <button
        onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
        className="text-muted-foreground hover:text-foreground transition-colors"
        aria-label="Cambiar tema"
      >
        <Sun className="h-4 w-4 hidden dark:block" />
        <Moon className="h-4 w-4 block dark:hidden" />
      </button>
    </header>
  );
}
