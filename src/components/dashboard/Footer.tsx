export function Footer() {
  return (
    <footer className="px-6 md:px-10 py-6 mt-4">
      <div className="h-px bg-border mb-6" />
      <div className="flex flex-col md:flex-row items-center justify-between gap-3 text-xs text-muted-foreground">
        <span className="font-medium text-foreground">
          Open<span className="text-primary"> · </span>Tren
        </span>
        <p>Datos de puntualidad ferroviaria española · Fuente: Renfe / ADIF</p>
        <p>© {new Date().getFullYear()} OpenTren</p>
      </div>
    </footer>
  );
}
