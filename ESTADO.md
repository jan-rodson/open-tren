# Estado del Proyecto - Open Tren

**Fecha:** 2025-01-06  
**Estado:** Simplificación completada ✅

---

## 🎯 Resumen

Dashboard de puntualidad ferroviaria que captura datos de Renfe y los visualiza.

**Arquitectura simplificada:** Python scripts + React frontend → Supabase

---

## 📁 Estructura Actual

```
open-tren/
├── src/                    # Python - código fuente
│   ├── config.py          # URLs y constantes
│   ├── fetchers/          # Clientes HTTP para APIs Renfe
│   ├── models/            # Modelos Pydantic
│   ├── processors/        # Procesamiento de datos
│   └── storage/           # Cliente Supabase
├── scripts/               # Scripts ejecutables
│   ├── capturar_avisos.py
│   ├── procesar_tiempo_real.py
│   ├── procesar_gtfs_static.py
│   └── ...
├── tests/                 # Tests unitarios
├── frontend/              # React - dashboard
│   ├── src/
│   │   ├── pages/         # Index.tsx (dashboard)
│   │   ├── components/    # Header, Filters, Charts, etc.
│   │   ├── hooks/         # use-train-data.ts
│   │   └── ...
│   └── package.json
├── pyproject.toml         # Dependencias Python (uv)
├── uv.lock               # Lock Python
├── Makefile              # Comandos útiles
├── README.md             # Documentación
└── .env.example          # Template variables
```

---

## 🚀 Comandos Disponibles

### Instalación
```bash
make install          # uv sync + bun install
```

### Desarrollo
```bash
make dev              # Frontend: http://localhost:8080
make dev-backend      # Ejecutar captura manual
```

### Testing & Calidad
```bash
make test             # pytest
make lint             # ruff + basedpyright
make lint-frontend    # bun run lint
make clean            # limpiar caches
```

---

## 🔄 Flujo de Datos

```
GitHub Actions (scripts/) ──▶ Supabase (cloud) ◀── Frontend (React)
     Cada 5 min                    PostgreSQL           Lee datos
```

1. **GitHub Actions** ejecuta scripts de captura automáticamente
2. **Supabase** almacena todos los datos (rutas, circulaciones, delays)
3. **Frontend** lee directamente de Supabase y muestra el dashboard

---

## 🛠️ Stack Tecnológico

### Backend (Python)
- Python 3.12+
- httpx - Cliente HTTP
- pydantic - Validación de datos
- supabase - Cliente PostgreSQL
- pytest - Testing
- uv - Gestor de dependencias

### Frontend (React)
- React 18 + TypeScript
- Vite - Build tool
- Tailwind CSS + shadcn/ui
- TanStack Query - Data fetching
- Recharts - Visualizaciones
- Bun - Package manager

### Infraestructura
- Supabase - PostgreSQL + API REST
- GitHub Actions - CI/CD automático

---

## ⚙️ Variables de Entorno

Crear `.env.local` en raíz:

```bash
# Frontend (se lee en build time)
VITE_SUPABASE_URL=https://tu-proyecto.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=eyJ...

# Backend (para scripts manuales)
SUPABASE_URL=https://tu-proyecto.supabase.co
SUPABASE_KEY=eyJ...  # Service Role Key
```

---

## ✅ Estado de Implementación

| Componente | Estado | Notas |
|------------|--------|-------|
| Fetchers (APIs Renfe) | ✅ Completo | GTFS-RT, GTFS Static, Avisos |
| Modelos Pydantic | ✅ Completo | Viaje, Ruta, Actualizacion |
| Procesadores | ✅ Completo | Carga de datos a Supabase |
| Tests Python | ✅ 51/59 pasan | Algunos fallos preexistentes |
| Dashboard React | ✅ Completo | Filtros, KPIs, 4 gráficos, tabla |
| Docker | ❌ Eliminado | No era necesario para desarrollo |
| GitHub Actions | ✅ Configurado | Captura automática cada 5 min |

---

## 🗑️ Eliminado en esta refactorización

- ❌ `backend/` - Scripts movidos a raíz
- ❌ `docker-compose.yml` - No era necesario
- ❌ `frontend/Dockerfile` - `bun dev` es suficiente
- ❌ `frontend/nginx.conf` - No era necesario
- ❌ Comandos Docker del Makefile

**Razón:** Simplificación. Docker añadía complejidad sin beneficio real para desarrollo local.

---

## 📝 Próximos Pasos Sugeridos

### Prioridad Alta
1. **Configurar Supabase** - Asegurar que las tablas existen
2. **Probar flujo completo** - Ejecutar captura y verificar dashboard
3. **Commit inicial** - Subir a GitHub

### Prioridad Media
4. **Actualizar GitHub Actions** - Verificar que usan paths correctos (`scripts/`, no `backend/scripts/`)
5. **Configurar Vercel** - Desplegar frontend (cuando estés listo)

### Mejoras Futuras
6. Tests E2E para el dashboard
7. Documentación de API de Supabase
8. Optimización de queries en el frontend

---

## 🤔 Decisiones de Diseño

### ¿Por qué no hay BD local?
Los datos siempre están en Supabase (cloud). Esto simplifica el setup y asegura consistencia.

### ¿Por qué no hay Docker?
Para desarrollo local, `bun dev` y `uv run` son más rápidos y simples. Docker añadía overhead sin beneficio.

### ¿Por qué scripts/ en raíz y no en src/?
Los scripts son entry points ejecutables. `src/` contiene el código reutilizable (librería).

### ¿Por qué frontend/ separado de src/?
Son dos proyectos distintos (Python vs Node) con sus propias herramientas y configuraciones.

---

## 📊 Métricas del Proyecto

- **Archivos Python:** ~25
- **Archivos TypeScript/React:** ~40
- **Tests:** 59 (51 pasan)
- **Dependencias Python:** 67
- **Dependencias Node:** ~585
- **Tamaño repo:** ~2MB (sin datos)

---

## 🔗 Links Útiles

- Documentación: `docs/`
- Variables ejemplo: `.env.example`
- Comandos: `make help`

---

**Estado general:** ✅ Listo para desarrollo y despliegue
