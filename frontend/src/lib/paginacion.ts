/** Máximo de filas que PostgREST devuelve de una vez. */
export const PAGE_SIZE = 1000;

/** Parte de una consulta de supabase-js que se puede paginar con `range`. */
interface ConsultaPaginada<T> {
  range(from: number, to: number): PromiseLike<{ data: T[] | null; error: unknown }>;
}

/** Todas las filas de una consulta, que debe tener un orden estable. */
export async function fetchAllRows<T>(queryBuilder: ConsultaPaginada<T>): Promise<T[]> {
  const allData: T[] = [];
  let from = 0;
  let hasMore = true;

  while (hasMore) {
    const { data, error } = await queryBuilder.range(from, from + PAGE_SIZE - 1);
    if (error) throw error;
    if (data) allData.push(...data);
    hasMore = data?.length === PAGE_SIZE;
    from += PAGE_SIZE;
  }

  return allData;
}
