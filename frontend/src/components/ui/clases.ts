/** Clases que comparten varias piezas. */

export const FOCO = "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

export const BOTON = `inline-flex items-center justify-center whitespace-nowrap rounded-md transition-colors hover:bg-accent hover:text-accent-foreground ${FOCO}`;

/** Lo que se despliega encima de la página, con la animación al abrir y al cerrar. */
export const EMERGENTE =
  "z-50 rounded-md border bg-popover text-popover-foreground shadow-md outline-none data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95 data-[side=bottom]:slide-in-from-top-2 data-[side=top]:slide-in-from-bottom-2";
