import { Train } from "lucide-react";

export function Header() {
  return (
    <header className="border-b border-border px-6 py-4">
      <div className="flex items-center gap-3">
        <Train className="h-6 w-6 text-primary" />
        <div>
          <h1 className="text-xl font-bold text-foreground">OpenTren</h1>
          <p className="text-sm text-muted-foreground">
            Puntualidad de la red ferroviaria española
          </p>
        </div>
      </div>
    </header>
  );
}
