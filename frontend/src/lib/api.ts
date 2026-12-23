/** Filas que da la API como mucho en cada respuesta (`PGRST_DB_MAX_ROWS`). */
const FILAS_POR_PAGINA = 1000;

type Parametros = Record<string, string | number | null | undefined>;

/**
 * Lee de la API pública, PostgREST. Está en la misma dirección que la web y no necesita clave.
 *
 * Los parámetros sin valor no se envían.
 */
export async function leer<T>(recurso: string, parametros: Parametros): Promise<T> {
  const consulta = new URLSearchParams();
  for (const [nombre, valor] of Object.entries(parametros)) {
    if (valor != null) consulta.set(nombre, String(valor));
  }
  const respuesta = await fetch(`/rest/v1/${recurso}?${consulta}`);
  if (!respuesta.ok) throw new Error(`La API ha respondido ${respuesta.status} a «${recurso}»`);
  return respuesta.json();
}

/** Lee todas las filas, página a página. `order` tiene que dar un orden único. */
export async function leerTodas<T>(recurso: string, parametros: Parametros): Promise<T[]> {
  const filas: T[] = [];
  let pagina: T[];
  do {
    pagina = await leer<T[]>(recurso, { ...parametros, limit: FILAS_POR_PAGINA, offset: filas.length });
    filas.push(...pagina);
  } while (pagina.length === FILAS_POR_PAGINA);
  return filas;
}
