import { clsx } from "clsx";

/** Hueco de algo que se está cargando. */
export function Skeleton({ className }: { className: string }) {
  return (
    <div className={clsx("animate-pulse rounded-md bg-muted", className)}>
      <span className="sr-only">Cargando</span>
    </div>
  );
}
