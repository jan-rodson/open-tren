import { Parada } from "@/types/train";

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
  return paradas
    .filter(({ nombre }) => {
      const candidato = normalizar(nombre);
      return palabras.every((palabra) => candidato.includes(palabra));
    })
    .sort((a, b) => empieza(b) - empieza(a) || a.nombre.localeCompare(b.nombre, "es"));
}

/** Cifras del número de tren: se puede pegar tal como viene en el billete, «AVE 03162». */
export function limpiarNumero(texto: string): string {
  return texto.replace(/\D/g, "").slice(0, 6);
}
