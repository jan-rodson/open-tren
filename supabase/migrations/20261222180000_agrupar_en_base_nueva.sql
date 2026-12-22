-- En una base recién creada aún no hay estadísticas y PostgreSQL agrupaba los números con bucles
-- anidados: 15 s por día, más de los 8 s que deja la API, y la carga del GTFS se quedaba a medias.
-- Sin ellos tarda 0,1 s, con estadísticas o sin ellas.
alter function public.agrupar_numeros(date) set enable_nestloop = off;
