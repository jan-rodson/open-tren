import { useEffect } from "react";
import { CircleMarker, MapContainer, Polyline, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { minutosRetraso, ParadaSeguida, severidadPosicion, Tramo } from "@/lib/mapa";
import { getDelaySeverity } from "@/lib/train-utils";
import { ClaveTren, Posicion } from "@/types/train";
import { aspecto } from "./severidad";

const PENINSULA: [[number, number], [number, number]] = [
  [36, -9.3],
  [43.8, 3.3],
];

export interface MapaTrenesProps {
  posiciones: Posicion[];
  /** Tren elegido; los demás se atenúan. */
  seleccion: ClaveTren | null;
  paradas: ParadaSeguida[];
  tramos: Tramo[];
  onSeleccionar: (tren: ClaveTren) => void;
}

/** Encuadra el recorrido al elegir un tren, sin moverse cuando solo se refrescan sus datos. */
function Encuadre({ clave, paradas }: { clave: string | null; paradas: ParadaSeguida[] }) {
  const mapa = useMap();
  const listo = paradas.length > 0;

  useEffect(() => {
    if (!clave) mapa.fitBounds(PENINSULA);
    else if (listo) {
      mapa.fitBounds(
        paradas.map(({ parada }) => [parada.latitud, parada.longitud]),
        { padding: [40, 40], maxZoom: 13 },
      );
    }
    // `paradas` cambia en cada recarga: solo cuenta la primera vez que llegan.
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

/** Color de un tramo o de una parada; sin dato, el del texto, que destaca sobre el mapa gris. */
const colorRetraso = (retraso: number | null) =>
  retraso === null ? "hsl(var(--foreground))" : aspecto(getDelaySeverity(retraso)).color;

const textoRetraso = (minutos: number) => (minutos > 0 ? `+${minutos} min` : "En hora");

export function MapaTrenes({ posiciones, seleccion, paradas, tramos, onSeleccionar }: MapaTrenesProps) {
  const clave = seleccion && `${seleccion.codigo_tren}-${seleccion.fecha}`;
  const esElegido = (p: Posicion) =>
    p.codigo_tren === seleccion?.codigo_tren && p.fecha === seleccion?.fecha;
  // En SVG manda el orden de pintado: el tren elegido va encima.
  const ordenadas = [...posiciones].sort((a, b) => Number(esElegido(a)) - Number(esElegido(b)));

  return (
    // `isolate`: los z-index de Leaflet taparían los menús desplegables.
    <MapContainer bounds={PENINSULA} scrollWheelZoom={false} className="mapa isolate h-full w-full">
      <TileLayer
        className="mapa-teselas"
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={19}
        attribution='© <a href="https://www.openstreetmap.org/copyright">colaboradores de OpenStreetMap</a>'
      />
      <AjusteTamano />
      <ZoomConRueda />
      <Encuadre clave={clave} paradas={paradas} />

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
        const { fecha, circulaciones: circulacion } = p;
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
                {circulacion?.rutas?.tipo_servicio} {p.codigo_tren}
              </strong>
              {circulacion ? (
                <>
                  <div>
                    {circulacion.rutas?.origen_nombre} → {circulacion.rutas?.destino_nombre}
                  </div>
                  <div>{textoRetraso(minutosRetraso(circulacion.delay_segundos))}</div>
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
