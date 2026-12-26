import { Parada } from "@/tipos";

/** Texto sin tildes ni mayúsculas, para comparar lo que se escribe con el nombre de una estación. */
function normalizar(texto: string): string {
  return texto
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();
}

/** Estaciones que contienen todas las palabras escritas; primero las que empiezan por ellas. */
export function buscarParadas(paradas: Parada[], texto: string): Parada[] {
  const buscado = normalizar(texto).trim();
  const palabras = buscado.split(/\s+/);
  const empieza = ({ nombre }: Parada) => Number(normalizar(nombre).startsWith(buscado));
  // Atocha Cercanías se ordena justo detrás de Puerta de Atocha, la de los AVE.
  const orden = ({ nombre }: Parada) => nombre.replace("-Atocha ", "-Puerta de Atocha-");
  return paradas
    .filter(({ nombre }) => {
      const candidato = normalizar(nombre);
      return palabras.every((palabra) => candidato.includes(palabra));
    })
    .sort((a, b) => empieza(b) - empieza(a) || orden(a).localeCompare(orden(b), "es"));
}

/** Cifras del número de tren: se puede pegar tal como viene en el billete, «AVE 03162». */
export function limpiarNumero(texto: string): string {
  return texto.replace(/\D/g, "").slice(0, 6);
}
