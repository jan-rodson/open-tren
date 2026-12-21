.PHONY: install dev dev-backend test lint clean help

# Colores para output
BLUE=\033[36m
GREEN=\033[32m
YELLOW=\033[33m
NC=\033[0m

help:
	@echo "$(BLUE)Open Tren - Comandos disponibles:$(NC)"
	@echo ""
	@echo "$(GREEN)Instalación:$(NC)"
	@echo "  make install          Instalar dependencias Python y frontend"
	@echo ""
	@echo "$(GREEN)Desarrollo:$(NC)"
	@echo "  make dev              Iniciar frontend (http://localhost:8080)"
	@echo "  make dev-backend      Ejecutar captura de avisos"
	@echo ""
	@echo "$(GREEN)Testing:$(NC)"
	@echo "  make test             Ejecutar tests de Python"
	@echo ""
	@echo "$(GREEN)Calidad:$(NC)"
	@echo "  make lint             Ejecutar linter Python"
	@echo "  make lint-frontend    Ejecutar linter frontend"
	@echo ""
	@echo "$(YELLOW)Nota: Configura .env.local con tus credenciales de Supabase$(NC)"

install:
	@echo "$(BLUE)Instalando dependencias Python...$(NC)"
	uv sync
	@echo "$(GREEN)✓ Python listo$(NC)"
	@echo "$(BLUE)Instalando frontend...$(NC)"
	cd frontend && bun install
	@echo "$(GREEN)✓ Frontend listo$(NC)"

dev:
	@echo "$(BLUE)Iniciando frontend...$(NC)"
	@echo "$(YELLOW)http://localhost:8080$(NC)"
	cd frontend && bun dev

dev-backend:
	@echo "$(BLUE)Ejecutando captura...$(NC)"
	uv run python scripts/capturar_avisos.py

test:
	@echo "$(BLUE)Ejecutando tests...$(NC)"
	uv run pytest tests/ -v

lint:
	@echo "$(BLUE)Linting Python...$(NC)"
	uv run ruff check . && uv run basedpyright
	@echo "$(GREEN)✓ Python OK$(NC)"

lint-frontend:
	@echo "$(BLUE)Linting frontend...$(NC)"
	cd frontend && bun run lint
	@echo "$(GREEN)✓ Frontend OK$(NC)"

clean:
	@echo "$(BLUE)Limpiando...$(NC)"
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "node_modules" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "dist" -exec rm -rf {} + 2>/dev/null || true
	@echo "$(GREEN)✓ Limpieza completada$(NC)"
