import { describe, expect, it } from "vitest";
import { circulacion, horarios, posicion } from "@/test/datos";
import { Observacion } from "@/types/train";
import {
  decodificarPolilinea,
  filtrarPosiciones,
  posicionesRecientes,
  seguirParadas,
  severidadPosicion,
  tramosRecorrido,
  tramosRed,
  viaEntre,
} from "./mapa";

/** Ejemplo oficial del formato: tres puntos. */
const POLILINEA = "_p~iF~ps|U_ulLnnqC_mqNvxq`@";

const observacion = (hora: string, parada_id: string | null, minutos: number): Observacion => ({
  capturado_en: `2026-12-21T${hora}:00Z`,
  parada_id,
  delay_segundos: minutos * 60,
});

const resumen = (observaciones: Observacion[], ahora: string) =>
  seguirParadas(horarios(), observaciones, new Date(`2026-12-21T${ahora}:00Z`)).map(
    ({ estado, retraso }) => [estado, retraso],
  );

describe("decodificarPolilinea", () => {
  it("decodifica el ejemplo oficial", () => {
    expect(decodificarPolilinea(POLILINEA)).toEqual([
      [38.5, -120.2],
      [40.7, -120.95],
      [43.252, -126.453],
    ]);
  });
});

describe("viaEntre", () => {
  const [madrid, toledo] = horarios().map((h) => h.paradas); // 00004 y 00003

  it("invierte el trazado al recorrerlo de la parada mayor a la menor", () => {
    const trazados = { "00003-00004": POLILINEA };

    expect(viaEntre(trazados, toledo, madrid)[0]).toEqual([38.5, -120.2]);
    expect(viaEntre(trazados, madrid, toledo)[0]).toEqual([43.252, -126.453]);
  });

  it("dibuja una recta si no se conoce el trazado", () => {
    expect(viaEntre({}, madrid, toledo)).toEqual([
      [40, -4],
      [39, -4],
    ]);
  });
});

describe("seguirParadas", () => {
  it("se queda con la última observación de cada parada", () => {
    const observaciones = [
      observacion("09:10", "00003", 4),
      observacion("09:25", "00003", 8),
      observacion("09:45", "00002", 12),
    ];

    expect(resumen(observaciones, "09:50")).toEqual([
      ["pasada", null],
      ["pasada", 8],
      ["proxima", 12],
      ["pendiente", null],
    ]);
  });

  it("estima las paradas que quedan entre dos observadas", () => {
    const paradas = seguirParadas(
      horarios(),
      [observacion("08:55", "00004", 2), observacion("10:05", "00001", 11)],
      new Date("2026-12-21T10:10:00Z"),
    );

    expect(paradas.map(({ retraso, estimado }) => [retraso, estimado])).toEqual([
      [2, false],
      [5, true],
      [8, true],
      [11, false],
    ]);
  });

  it("da por pasada una parada que no dio tiempo a observar", () => {
    expect(resumen([observacion("10:15", "00001", 0)], "10:20")).toEqual([
      ["pasada", null],
      ["pasada", null],
      ["pasada", null],
      ["proxima", 0],
    ]);
  });

  it("termina el viaje al pasar la hora de llegada con su retraso", () => {
    const observaciones = [observacion("10:20", "00001", 20)];

    expect(resumen(observaciones, "10:45")[3]).toEqual(["proxima", 20]);
    expect(resumen(observaciones, "10:55")[3]).toEqual(["pasada", 20]);
  });

  it("se guía por el horario si no hay observaciones con parada", () => {
    expect(resumen([observacion("09:40", null, 0)], "09:45").map(([estado]) => estado)).toEqual([
      "pasada",
      "pasada",
      "proxima",
      "pendiente",
    ]);
  });

  it("no falla sin horarios", () => {
    expect(seguirParadas([], [], new Date())).toEqual([]);
  });
});

describe("tramosRecorrido", () => {
  it("da a los tramos por recorrer el retraso previsto", () => {
    const observaciones = [observacion("09:25", "00003", 8), observacion("09:45", "00002", 12)];
    const paradas = seguirParadas(horarios(), observaciones, new Date("2026-12-21T09:50:00Z"));

    expect(tramosRecorrido(paradas, {}).map(({ recorrido, retraso }) => [recorrido, retraso])).toEqual([
      [true, 8],
      [false, 12],
      [false, 12],
    ]);
  });
});

describe("tramosRed", () => {
  const [madrid, toledo, , sevilla] = horarios().map((h) => h.paradas);
  const tramo = (parada_a: string, parada_b: string) => ({ parada_a, parada_b, trenes: 4, delay_segundos: 290 });

  it("pinta los tramos cortos encima de los largos e ignora paradas desconocidas", () => {
    const red = tramosRed(
      [
        tramo(toledo.parada_id, madrid.parada_id),
        tramo("99999", madrid.parada_id),
        tramo(sevilla.parada_id, madrid.parada_id),
      ],
      [madrid, toledo, sevilla],
      {},
    );

    expect(red.map(({ extremos, retraso, trenes }) => [extremos[0].nombre, retraso, trenes])).toEqual([
      ["Sevilla", 5, 4],
      ["Toledo", 5, 4],
    ]);
  });
});

describe("posiciones", () => {
  it("descarta las que llevan más de diez minutos sin renovarse", () => {
    const reciente = posicion();
    const antigua = posicion({ capturado_en: "2026-12-21T09:45:00Z" });

    expect(posicionesRecientes([reciente, antigua], new Date("2026-12-21T10:01:00Z"))).toEqual([reciente]);
  });

  it("filtra por ruta y descarta las que no tienen", () => {
    const sevilla = posicion();
    const oviedo = posicion({
      circulaciones: circulacion({
        rutas: { route_id: "R2", tipo_servicio: "AVE", origen_nombre: "Madrid", destino_nombre: "Oviedo" },
      }),
    });
    const especial = posicion({ circulaciones: null });
    const todas = [sevilla, oviedo, especial];
    const filtrar = (filtros: Partial<Parameters<typeof filtrarPosiciones>[1]>) =>
      filtrarPosiciones(todas, { origen: null, destino: null, tipoServicio: null, ...filtros });

    expect(filtrar({})).toEqual(todas);
    expect(filtrar({ tipoServicio: "AVE" })).toEqual([sevilla, oviedo]);
    expect(filtrar({ origen: "Madrid", destino: "Oviedo" })).toEqual([oviedo]);
  });

  it("no da por puntual un tren que no está en los horarios", () => {
    expect(severidadPosicion(posicion({ circulaciones: null }))).toBeNull();
    expect(severidadPosicion(posicion())).toBe("ok");
    expect(severidadPosicion(posicion({ circulaciones: circulacion({ delay_segundos: 900 }) }))).toBe("severe");
  });
});
