.PHONY: help gen-env up desplegar down logs psql copia restaurar reset-db install dev dev-backend test test-frontend lint lint-frontend check clean

# Colores para output
BLUE=\033[36m
GREEN=\033[32m
YELLOW=\033[33m
NC=\033[0m

help:
	@echo "$(BLUE)Open Tren - Comandos disponibles:$(NC)"
	@echo ""
	@echo "$(GREEN)Despliegue con contenedores:$(NC)"
	@echo "  make gen-env          Crear .env con claves generadas (no pisa uno existente)"
	@echo "  make up               Construir y levantar todo: front, ingesta y base de datos"
	@echo "  make desplegar        En el servidor: traer lo último de main y levantarlo"
	@echo "  make down             Parar los contenedores (los datos se conservan)"
	@echo "  make logs             Seguir los logs de la ingesta"
	@echo "  make psql             Abrir una consola SQL de la base"
	@echo "  make copia            Hacer ya la copia de hoy en ./copias"
	@echo "  make restaurar COPIA=copias/<fichero>  Sustituir la base por esa copia"
	@echo "  make reset-db         Parar y borrar los volúmenes (¡borra los datos!)"
	@echo ""
	@echo "$(GREEN)Instalación:$(NC)"
	@echo "  make install          Instalar dependencias Python y frontend"
	@echo ""
	@echo "$(GREEN)Desarrollo:$(NC)"
	@echo "  make dev              Iniciar frontend en modo desarrollo (http://localhost:5173)"
	@echo "  make dev-backend      Ejecutar el programador de ingesta en local"
	@echo ""
	@echo "$(GREEN)Testing y calidad:$(NC)"
	@echo "  make test             Ejecutar tests de Python"
	@echo "  make test-frontend    Ejecutar tests del frontend"
	@echo "  make lint             ruff + basedpyright"
	@echo "  make lint-frontend    typecheck + eslint del frontend"
	@echo "  make check            Todo lo anterior"
	@echo ""
	@echo "$(YELLOW)Nota: para el compose hace falta .env (make gen-env).$(NC)"

gen-env:
	@echo "$(BLUE)Generando .env...$(NC)"
	python3 -m src.env

up:
	@echo "$(BLUE)Levantando el stack completo...$(NC)"
	@mkdir -p copias  # si la crea Docker, es de root
	docker compose up -d --build --remove-orphans

desplegar:
	git pull --ff-only
	$(MAKE) up

down:
	docker compose down

logs:
	docker compose logs -f ingest

psql:
	docker compose exec db psql -U postgres

copia:
	docker compose exec copias copiar

# Va en una sola transacción: si falla, la base queda como estaba. Antes guarda la actual.
# Hace falta el superusuario porque la copia incluye permisos que da la imagen de Supabase.
restaurar:
	@test -f "copias/$(notdir $(COPIA))" || { echo "Uso: make restaurar COPIA=copias/<fichero>"; exit 1; }
	docker compose stop ingest
	docker compose exec copias pg_dump --format=custom --schema=public --schema=supabase_migrations \
		--file=/copias/antes-de-restaurar-$(shell date +%F-%H%M%S).dump
	docker compose exec copias pg_restore --username=supabase_admin --dbname=postgres \
		--clean --if-exists --single-transaction /copias/$(notdir $(COPIA))
	docker compose exec copias vacuumdb --analyze-only --quiet --schema=public
	docker compose up -d

reset-db:
	@echo "$(YELLOW)¡Se van a borrar los volúmenes con los datos!$(NC)"
	docker compose down -v

install:
	@echo "$(BLUE)Instalando dependencias Python...$(NC)"
	uv sync
	@echo "$(GREEN)✓ Python listo$(NC)"
	@echo "$(BLUE)Instalando frontend...$(NC)"
	cd frontend && npm ci
	@echo "$(GREEN)✓ Frontend listo$(NC)"

dev:
	@echo "$(BLUE)Iniciando frontend...$(NC)"
	@echo "$(YELLOW)http://localhost:5173$(NC)"
	cd frontend && npm run dev

dev-backend:
	@echo "$(BLUE)Ejecutando programador de ingesta...$(NC)"
	uv run python scripts/ingestar.py

test:
	@echo "$(BLUE)Ejecutando tests de Python...$(NC)"
	uv run pytest tests/ -v

test-frontend:
	@echo "$(BLUE)Ejecutando tests del frontend...$(NC)"
	cd frontend && npm test

lint:
	@echo "$(BLUE)Linting Python...$(NC)"
	uv run ruff check . && uv run ruff format --check . && uv run basedpyright
	@echo "$(GREEN)✓ Python OK$(NC)"

lint-frontend:
	@echo "$(BLUE)Linting frontend...$(NC)"
	cd frontend && npm run typecheck && npm run lint
	@echo "$(GREEN)✓ Frontend OK$(NC)"

check: test lint test-frontend lint-frontend

clean:
	@echo "$(BLUE)Limpiando...$(NC)"
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "node_modules" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "dist" -exec rm -rf {} + 2>/dev/null || true
	@echo "$(GREEN)✓ Limpieza completada$(NC)"
