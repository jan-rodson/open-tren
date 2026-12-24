import { useMemo, useState } from "react";
import { clsx } from "clsx";
import { ChevronDown } from "lucide-react";
import { BOTON } from "@/components/ui/clases";
import { Command, CommandEmpty, CommandInput, CommandItem, CommandList } from "@/components/ui/command";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { buscarParadas } from "@/lib/busqueda";
import { Estacion, Parada } from "@/tipos";

/** Hay más de mil estaciones: se enseñan las primeras y el resto aparece al escribir. */
const MAXIMO = 50;

interface SelectorParadaProps {
  etiqueta: string;
  valor: Estacion | null;
  paradas: Parada[];
  onCambio: (parada: Parada | null) => void;
  className: string;
}

/** Lista de estaciones en la que se puede escribir parte del nombre, con o sin tildes. */
export function SelectorParada({ etiqueta, valor, paradas, onCambio, className }: SelectorParadaProps) {
  const [abierto, setAbierto] = useState(false);
  const [texto, setTexto] = useState("");
  const encontradas = useMemo(() => buscarParadas(paradas, texto), [paradas, texto]);

  const abrir = (abrir: boolean) => {
    setAbierto(abrir);
    setTexto("");
  };
  const elegir = (parada: Parada | null) => {
    onCambio(parada);
    abrir(false);
  };

  return (
    <Popover open={abierto} onOpenChange={abrir}>
      <PopoverTrigger
        role="combobox"
        aria-label={valor ? `${etiqueta}: ${valor.nombre}` : etiqueta}
        className={clsx(BOTON, className, "min-w-0", !valor && "text-muted-foreground")}
      >
        <span className="flex-1 truncate text-left">{valor?.nombre ?? etiqueta}</span>
        <ChevronDown className="h-4 w-4 shrink-0 opacity-50" />
      </PopoverTrigger>
      <PopoverContent className="w-72">
        <Command shouldFilter={false}>
          <CommandInput value={texto} onValueChange={setTexto} placeholder="Busca una estación" />
          <CommandList>
            <CommandEmpty>No hay ninguna estación con ese nombre.</CommandEmpty>
            {valor && !texto && (
              <CommandItem value="cualquiera" onSelect={() => elegir(null)} className="text-muted-foreground">
                Cualquier estación
              </CommandItem>
            )}
            {encontradas.slice(0, MAXIMO).map((parada) => (
              <CommandItem key={parada.parada_id} value={parada.parada_id} onSelect={() => elegir(parada)}>
                {parada.nombre}
              </CommandItem>
            ))}
            {encontradas.length > MAXIMO && (
              <p className="px-2 py-1.5 text-xs text-muted-foreground">
                Escribe para ver las otras {(encontradas.length - MAXIMO).toLocaleString("es-ES")}
              </p>
            )}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
