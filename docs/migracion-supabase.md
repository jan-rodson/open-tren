# Migración a Supabase

## Situación Actual

- **9,124 viajes** en `circulaciones`
- **645 rutas** en `rutas`
- **11 MB** de datos
- Docker local con PostgreSQL 16

## Esquema Actual

### circulaciones
| Columna | Tipo | Notes |
|---------|------|-------|
| trip_id | TEXT PK | |
| codigo_tren | TEXT | |
| fecha | DATE | |
| route_id | TEXT FK | |
| hora_salida | TIME | |
| hora_llegada | TIME | |
| delay_segundos | INTEGER | Default 0 |
| created_at | TIMESTAMPTZ | Default now() |
| updated_at | TIMESTAMPTZ | Default now() |

### rutas
| Columna | Tipo |
|---------|------|
| route_id | TEXT PK |
| tipo_servicio | TEXT |
| origen_nombre | TEXT |
| destino_nombre | TEXT |

### paradas
| Columna | Tipo |
|---------|------|
| stop_id | INTEGER PK |
| stop_nombre | TEXT |
| stop_lat | DOUBLE PRECISION |
| stop_lon | DOUBLE PRECISION |

## Pasos de Migración

### 1. Crear Proyecto Supabase

1. Ir a https://supabase.com/dashboard
2. Crear nuevo proyecto "open-tren"
3. Esperar a que esté listo (~2 min)
4. Obtener credentials del panel Settings > Database

### 2. Exportar Datos Locales

```bash
# Exportar todo (esquema + datos)
docker exec opentren-pg pg_dump -U opentren -d opentren -Fc -f /tmp/opentren_dump.dump
docker cp opentren-pg:/tmp/opentren_dump.dump ./opentren_dump.dump

# Verificar tamaño
ls -lh opentren_dump.dump
```

### 3. Restaurar en Supabase

```bash
# Connection string de Supabase (Settings > Database > Connection string)
# Formato: postgresql://postgres.[PROJECT-REF]:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres

pg_restore \
  --verbose \
  --clean \
  --if-exists \
  --no-owner \
  --no-acl \
  --dbname "$SUPABASE_URL" \
  ./opentren_dump.dump
```

### 4. O Alternativa: pg_dump a SQL plano

```bash
# Exportar como SQL
docker exec opentren-pg pg_dump -U opentren -d opentren > opentren.sql

# Limpiar comandos específicos de Docker (opcional)
sed -i 's/OWNER TO opentren;//g' opentren.sql

# Importar via Supabase SQL Editor o psql
psql "$SUPABASE_URL" -f opentren.sql
```

### 5. Actualizar Configuración

En `.env`:
```bash
# Supabase
DATABASE_URL=postgresql://postgres.[REF]:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres

# Neon (alternativa)
DATABASE_URL=postgresql://user:pass@ep-xyz.aws.neon.tech/open_tren?sslmode=require
```

### 6. Verificar Migración

```sql
-- Verificar conteos
SELECT COUNT(*) FROM circulaciones;
SELECT COUNT(*) FROM rutas;

-- Verificar rangos
SELECT MIN(fecha), MAX(fecha) FROM circulaciones;

-- Verificar tipos de servicio
SELECT tipo_servicio, COUNT(*) FROM rutas GROUP BY tipo_servicio ORDER BY COUNT(*) DESC;
```

### 7. Crear Índices (si no vinieron)

```sql
-- Índice para delays grandes
CREATE INDEX IF NOT EXISTS idx_circ_delay
ON public.circulaciones (delay_segundos)
WHERE delay_segundos > 300;

-- Índice para fechas
CREATE INDEX IF NOT EXISTS idx_circ_fecha
ON public.circulaciones (fecha);

-- Índice para joins
CREATE INDEX IF NOT EXISTS idx_circ_route
ON public.circulaciones (route_id);
```

## Scripts Útiles

### Exportar
```bash
#!/bin/bash
# scripts/migrate/export_local.sh
docker exec opentren-pg pg_dump -U opentren -d opentren -Fc -f /tmp/opentren.dump
docker cp opentren-pg:/tmp/opentren.dump ./opentren.dump
echo "Exportado: $(ls -lh opentren.dump | awk '{print $5}')"
```

### Importar
```bash
#!/bin/bash
# scripts/migrate/import_supabase.sh
if [ -z "$SUPABASE_URL" ]; then
    echo "Error: SUPABASE_URL no configurada"
    exit 1
fi
pg_restore -d "$SUPABASE_URL" --no-owner --no-acl --clean --if-exists ./opentren.dump
echo "Importación completada"
```

## Consideraciones Post-Migración

- [ ] Actualizar workflows de GitHub Actions con nueva DATABASE_URL
- [ ] Actualizar secrets en GitHub repo
- [ ] Verificar que queries funcionan igual
- [ ] Probar conexión desde scripts locales
- [ ] Considerar habilitación de Row Level Security (RLS) si se exponen datos

## Alternativas

### Neon
- Más simple, solo PostgreSQL
- Bueno si no se necesitan features extra de Supabase
- Connection string más simple

### Mantener Docker + Supabase como staging
1. Docker local = entorno de desarrollo
2. Supabase = producción
3. Migrar datos cuando se valide todo

## Recursos

- [Supabase Database - Connection Pooling](https://supabase.com/docs/guides/database/connection-pooling)
- [Supabase - Import Data](https://supabase.com/docs/guides/database/import-data)
- [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)
- [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html)
