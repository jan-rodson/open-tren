# Open Tren 🚄

Dashboard de puntualidad ferroviaria en España.

## Qué es

Captura automáticamente datos de puntualidad de trenes Renfe y los muestra en un dashboard interactivo.

## Arquitectura

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  GitHub Actions │     │   Tu Máquina    │     │    Supabase     │
│  (Automático)   │     │                 │     │    (Cloud)      │
│                 │     │  ┌───────────┐  │     │                 │
│  scripts/       │────▶│  │ Frontend  │──┼────▶│  PostgreSQL   │
│  cada 5 min     │     │  │ :8080     │  │     │  + API        │
└─────────────────┘     │  └───────────┘  │     │                 │
                        └─────────────────┘     └─────────────────┘
```

- **scripts/**: Python, capturan datos de Renfe (ejecutados por GitHub Actions)
- **frontend/**: React, muestra el dashboard (lee de Supabase)
- **Supabase**: PostgreSQL en la nube (almacena los datos)

## Quick Start

```bash
# 1. Instalar dependencias
make install

# 2. Configurar variables de entorno
cp .env.example .env.local
# Editar .env.local con tus credenciales de Supabase

# 3. Iniciar frontend
make dev
# Abre http://localhost:8080
```

## Scripts Útiles

```bash
make dev              # Frontend en http://localhost:8080
make dev-backend      # Ejecutar captura manual
make test             # Tests de Python
make lint             # Linting Python
make lint-frontend    # Linting React
```

## Estructura

```
open-tren/
├── src/           # Python - fetchers, processors, models
├── scripts/       # Python - captura de datos
├── tests/         # Python - tests
├── frontend/      # React - dashboard
├── pyproject.toml # Dependencias Python
└── Makefile       # Comandos útiles
```

## Variables de Entorno

Crear `.env.local`:

```bash
# Frontend
VITE_SUPABASE_URL=https://tu-proyecto.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=tu-publishable-key

# Backend (para captura manual)
SUPABASE_URL=https://tu-proyecto.supabase.co
SUPABASE_KEY=tu-service-role-key
```

## Documentación

- [Fase 0: Exploración](./docs/fase-0-exploracion.md)
- [Fase 1: Pipeline de Ingesta](./docs/fase-1-1-pipeline-ingestion.md)

## Licencia

- Código: [MIT](./LICENSE)
- Datos: CC-BY-4.0 (Renfe)

---

*Proyecto independiente sin afiliación oficial con Renfe.*
