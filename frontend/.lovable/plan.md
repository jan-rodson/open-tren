

# Revisión en profundidad de OpenTren — Mejoras propuestas

Tras revisar toda la página, estos son los puntos mejorables organizados por categoría:

---

## 1. UX / Responsive

- **KPI cards en 5 columnas**: `grid-cols-5` se rompe en móvil. Debería ser `grid-cols-2 md:grid-cols-5` con el quinto KPI ocupando ancho completo o reorganizado.
- **FiltersBar en 4 columnas fijas**: Igual problema. En móvil los selects quedan diminutos. Mejor `grid-cols-2 md:grid-cols-4` con wrap.
- **Navegación móvil inexistente**: El nav tiene `hidden md:flex`, así que en móvil no hay forma de ir a "Importar". Falta un menú hamburguesa o tabs visibles.
- **Tabla sin scroll horizontal visible**: En pantallas pequeñas la tabla es ilegible. Podría beneficiarse de columnas priorizadas o un scroll indicator.

## 2. Gráficos

- **Scatter chart**: Los círculos no se renderizan correctamente — usar `<circle>` dentro de `<Scatter>` no es la forma correcta en Recharts. Debería usar la prop `shape` o `<Cell>` para colorear puntos.
- **Line chart con muchas fechas**: Si hay muchos días, el eje X se satura. Falta un `interval="preserveStartEnd"` o similar para rotar/reducir ticks.
- **Histograma**: Las etiquetas del eje X rotadas -45 grados se solapan si hay muchos bins. Podrían simplificarse.
- **Todos los gráficos**: Altura fija de 240px es pequeña. Podría ser más generosa (280-300px) para mejor legibilidad.

## 3. Datos y rendimiento

- **Filtrado por ruta en cliente**: Los filtros `origen`/`destino`/`tipoServicio` filtran en la tabla `rutas` con `.eq("rutas.campo")`, pero esto filtra la relación, no la query principal. Luego se hace `.filter(c => c.rutas !== null)` en cliente. Esto descarga TODOS los datos y filtra después, lo cual es ineficiente. Debería usarse un `inner join` o un filtro por `route_id` directo.
- **Query re-creada en cada paginación**: Dentro del `while` loop de `useCirculaciones`, el query builder se recrea en cada iteración. Podría optimizarse.

## 4. Chat IA

- **API key expuesta en cliente**: `VITE_ZAI_API_KEY` se envía directamente desde el frontend. Esto expone la key en el bundle. Debería proxearse a través de una edge function.
- **Sin historial persistente**: Al recargar se pierde toda la conversación.
- **Sin límite de contexto**: Se envían todos los mensajes previos sin truncar, lo que eventualmente supera el límite del modelo.

## 5. PDF

- **Misma vulnerabilidad de API key** que el chat.
- **`html2canvas` captura el tema oscuro**: Los gráficos se capturan con fondo oscuro, lo cual consume mucha tinta al imprimir. Idealmente se renderizaría una versión light para el PDF.

## 6. Página de importación

- **Sin autenticación**: Cualquiera puede importar datos. La página de import debería estar protegida.
- **Parser CSV naive**: `line.split(",")` no maneja comillas, saltos de línea internos, etc.
- **Sin header/footer compartido**: La página Import no usa el mismo layout que el dashboard. No tiene el header ni la navegación.

## 7. Visual / Polish

- **Footer inconsistente con header**: El footer usa `open<span>tren</span>` (todo minúsculas, sin espacio) mientras el header usa `Open · Tren`. Deberían unificarse.
- **Sin estado vacío atractivo**: Cuando no hay datos, solo aparece un texto plano. Podría tener un icono o ilustración.
- **Sin loading skeleton para gráficos**: Los KPIs tienen skeleton, pero los 4 gráficos no muestran nada durante la carga.

---

## Propuesta de implementación prioritaria

Ordeno por impacto y esfuerzo:

| # | Mejora | Esfuerzo |
|---|--------|----------|
| 1 | Responsive: KPIs, filtros y nav móvil | Medio |
| 2 | Mover API key a edge function (chat + PDF) | Medio |
| 3 | Fix filtrado por ruta (inner join) | Bajo |
| 4 | Unificar branding footer/header | Bajo |
| 5 | Loading skeletons para gráficos | Bajo |
| 6 | Proteger página de importación | Medio |
| 7 | Mejorar legibilidad de gráficos (altura, ticks) | Bajo |

Dime cuáles quieres abordar y en qué orden, y preparo el plan de implementación detallado.

