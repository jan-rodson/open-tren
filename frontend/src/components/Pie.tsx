import { Logo } from "./Logo";

const ENLACES = [
  { texto: "Origen de los datos: Renfe Operadora (CC BY 4.0)", url: "https://data.renfe.com/" },
  { texto: "Mapa: OpenStreetMap (ODbL)", url: "https://www.openstreetmap.org/copyright" },
  { texto: "Código (MIT)", url: "https://github.com/jan-rodson/open-tren" },
];

export function Pie() {
  return (
    <footer className="mx-6 mt-4 flex flex-col items-center justify-between gap-3 border-t border-border py-6 text-xs text-muted-foreground md:mx-10 md:flex-row">
      <span className="text-sm font-semibold tracking-[-0.02em] text-foreground">
        <Logo />
      </span>
      <ul className="flex flex-wrap justify-center gap-x-4 gap-y-1">
        {ENLACES.map(({ texto, url }) => (
          <li key={url}>
            <a href={url} className="underline-offset-4 hover:text-foreground hover:underline">
              {texto}
            </a>
          </li>
        ))}
      </ul>
      <p>Proyecto independiente, sin relación con Renfe</p>
    </footer>
  );
}
