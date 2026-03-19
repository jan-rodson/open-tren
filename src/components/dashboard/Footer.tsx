export function Footer() {
  return (
    <footer className="px-6 md:px-10 py-6 mt-4">
      <div className="h-px bg-border mb-6" />
      <div className="flex flex-col md:flex-row items-center justify-between gap-3 text-[10px] uppercase tracking-[0.15em] text-muted-foreground">
        <span
          className="font-semibold text-foreground tracking-[-0.02em] normal-case text-sm"
          style={{ fontFamily: "'Space Grotesk', sans-serif" }}
        >
          open<span className="text-muted-foreground">tren</span>
        </span>
        <p>Datos de puntualidad ferroviaria española · Fuente: Renfe / ADIF</p>
        <p>© {new Date().getFullYear()}</p>
      </div>
    </footer>
  );
}
