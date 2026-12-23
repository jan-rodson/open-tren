import { memo, useEffect } from "react";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { ParadaSeguida, Punto, retrasoPosicion, severidadPosicion, Tramo, TramoRed } from "@/lib/mapa";
import { idTren, numeroComercial, severidad, textoRetraso, textoRuta } from "@/lib/trenes";
import { ClaveTren, Posicion } from "@/tipos";
import { aspecto } from "./severidad";

const PENINSULA: [[number, number], [number, number]] = [
  [36, -9.3],
  [43.8, 3.3],
];

export interface MapaTrenesProps {
  /** Retraso medio de cada tramo de la red; se oculta al elegir un tren. */
  red: TramoRed[];
  /** Filtros de recorrido activos: al cambiar se encuadra lo que queda. */
  filtro: string | null;
  posiciones: Posicion[];
  /** Tren elegido; los demás se atenúan. */
  seleccion: ClaveTren | null;
  paradas: ParadaSeguida[];
  tramos: Tramo[];
  onSeleccionar: (tren: ClaveTren) => void;
}

/** Encuadra lo que se acaba de elegir, sin moverse cuando solo se refrescan sus datos. */
function Encuadre({ clave, puntos }: { clave: string | null; puntos: Punto[] }) {
  const mapa = useMap();
  const listo = puntos.length > 0;

  useEffect(() => {
    if (!clave) mapa.fitBounds(PENINSULA);
    else if (listo) mapa.fitBounds(puntos, { padding: [40, 40], maxZoom: 13 });
    // `puntos` cambia en cada recarga: solo cuenta la primera vez que llegan.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapa, clave, listo]);

  return null;
}

/** Leaflet no se entera de que su contenedor ha cambiado de tamaño. */
function AjusteTamano() {
  const mapa = useMap();
  useEffect(() => {
    const observador = new ResizeObserver(() => mapa.invalidateSize());
    observador.observe(mapa.getContainer());
    return () => observador.disconnect();
  }, [mapa]);
  return null;
}

/** El mapa está en mitad de la página: la rueda solo hace zoom después de pulsar en él. */
function ZoomConRueda() {
  const mapa = useMapEvents({
    click: () => mapa.scrollWheelZoom.enable(),
    mouseout: () => mapa.scrollWheelZoom.disable(),
  });
  return null;
}

/** Las vías y las paradas enseñan datos al pasar por encima, pero no se pulsan: sin el cursor de mano. */
const SIN_MANO = "![cursor:inherit]";

/** Color de un tramo o de una parada; sin dato, el del texto, que destaca sobre el mapa gris. */
const colorRetraso = (retraso: number | null) =>
  retraso === null ? "hsl(var(--foreground))" : aspecto(severidad(retraso)).color;

/** Retraso medio de la red. Son cientos de tramos: no se repintan al moverse los trenes. */
const Red = memo(function Red({ tramos }: { tramos: TramoRed[] }) {
  return tramos.map(({ clave, extremos: [a, b], puntos, retraso, trenes }) => (
    <Polyline
      key={clave}
      className={SIN_MANO}
      positions={puntos}
      pathOptions={{ color: colorRetraso(retraso), weight: 3, opacity: 0.7 }}
    >
      <Tooltip sticky>
        <strong>
          {a.nombre} – {b.nombre}
        </strong>
        <div>
          {textoRetraso(retraso)} de media · {trenes.toLocaleString("es-ES")} {trenes === 1 ? "tren" : "trenes"}
        </div>
      </Tooltip>
    </Polyline>
  ));
});

export function MapaTrenes({ red, filtro, posiciones, seleccion, paradas, tramos, onSeleccionar }: MapaTrenesProps) {
  const clave = seleccion && idTren(seleccion);
  const esElegido = (p: Posicion) => idTren(p) === clave;
  // En SVG manda el orden de pintado: el tren elegido va encima.
  const ordenadas = [...posiciones].sort((a, b) => Number(esElegido(a)) - Number(esElegido(b)));

  return (
    // `isolate`: los z-index de Leaflet taparían los menús desplegables.
    <MapContainer
      // Son mil trazos sin nombre: a un lector de pantalla solo le estorban para llegar a la lista.
      ref={(mapa) => mapa?.getPane("overlayPane")?.setAttribute("aria-hidden", "true")}
      bounds={PENINSULA}
      scrollWheelZoom={false}
      className="mapa isolate h-full w-full"
    >
      <TileLayer
        className="mapa-teselas"
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={19}
        attribution='© <a href="https://www.openstreetmap.org/copyright">colaboradores de OpenStreetMap</a>'
      />
      <AjusteTamano />
      <ZoomConRueda />
      <Encuadre
        clave={clave ?? filtro}
        puntos={
          seleccion
            ? paradas.map(({ parada }): Punto => [parada.latitud, parada.longitud])
            : red.flatMap(({ extremos }) => extremos.map((p): Punto => [p.latitud, p.longitud]))
        }
      />
      {!seleccion && <Red tramos={red} />}

      {/* Un borde del color del fondo separa el recorrido de las vías del mapa. */}
      <Polyline
        key={`${clave}-borde`}
        positions={tramos.map(({ puntos }) => puntos)}
        interactive={false}
        pathOptions={{ color: "hsl(var(--background))", weight: 10 }}
      />
      {tramos.map(({ puntos, recorrido, retraso }, i) => (
        <Polyline
          key={`${clave}-${i}`}
          positions={puntos}
          interactive={false}
          pathOptions={{ color: colorRetraso(retraso), weight: 5, opacity: recorrido ? 1 : 0.45 }}
        />
      ))}
      {paradas.map(({ orden, parada, estado, retraso, estimado }) => (
        <CircleMarker
          key={`${clave}-${orden}`}
          className={SIN_MANO}
          center={[parada.latitud, parada.longitud]}
          radius={4.5}
          pathOptions={{
            color: "hsl(var(--foreground))",
            weight: 1.5,
            fillColor: estado === "pasada" ? colorRetraso(retraso) : "hsl(var(--background))",
            fillOpacity: 1,
          }}
        >
          <Tooltip>
            <strong>{parada.nombre}</strong>
            {retraso !== null && (
              <div>
                {textoRetraso(retraso)}
                {estado === "proxima" && " (previsto)"}
                {estimado && " (estimado)"}
              </div>
            )}
          </Tooltip>
        </CircleMarker>
      ))}

      {ordenadas.map((p) => {
        const { color, radio } = aspecto(severidadPosicion(p));
        const elegido = esElegido(p);
        const opacidad = seleccion && !elegido ? 0.35 : 1;
        const { fecha, circulacion } = p;
        const retraso = retrasoPosicion(p);
        return (
          <CircleMarker
            key={p.vehiculo_id}
            center={[p.latitud, p.longitud]}
            radius={elegido ? radio + 3 : radio}
            pathOptions={{
              color: elegido ? "hsl(var(--foreground))" : "hsl(var(--background))",
              weight: elegido ? 3 : 1.5,
              opacity: opacidad,
              fillColor: color,
              fillOpacity: opacidad,
            }}
            eventHandlers={{
              click: () => {
                if (fecha) onSeleccionar({ codigo_tren: p.codigo_tren, fecha });
              },
            }}
          >
            <Tooltip>
              <strong>
                {circulacion?.ruta?.tipo_servicio} {numeroComercial(p.codigo_tren)}
              </strong>
              {circulacion ? (
                <>
                  <div>{circulacion.ruta && textoRuta(circulacion.ruta)}</div>
                  <div>{retraso === null ? "Sin datos de retraso" : textoRetraso(retraso)}</div>
                </>
              ) : (
                <div>Fuera de los horarios publicados</div>
              )}
            </Tooltip>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}
