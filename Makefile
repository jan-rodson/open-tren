.DEFAULT_GOAL := help
.PHONY: help gen-env up down logs psql historico copia restaurar reset-db desplegar install dev check lint test

help: ## Enseñar esta ayuda
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "  make %-11s %s\n", $$1, $$2 }' $(MAKEFILE_LIST)

gen-env: ## Crear .env con la contraseña de la base (no pisa uno existente)
	@test ! -e .env || { echo ".env ya existe: no se toca"; exit 1; }
	@umask 077; sed "s/^POSTGRES_PASSWORD=$$/&$$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')/" .env.example > .env

up: ## Construir y levantar todo en http://localhost:8080
	@mkdir -p copias  # si la crea Docker, es de root
	docker compose up -d --build --remove-orphans

down: ## Parar los contenedores; los datos se conservan
	docker compose down

logs: ## Seguir lo que hace la ingesta
	docker compose logs -f ingest

psql: ## Abrir una consola SQL de la base
	docker compose exec db psql -U postgres

historico: ## Cargar los días publicados en GitHub que falten en la base
	docker compose run --rm migrate python -m src.storage.historico

copia: ## Hacer ya la copia de hoy en ./copias
	docker compose exec copias copiar

# Guarda antes la base actual. Vaya bien o mal, la ingesta vuelve a arrancar.
restaurar: ## Sustituir la base por una copia: make restaurar COPIA=copias/<fichero>
	@test -f "copias/$(notdir $(COPIA))" || { echo "Uso: make restaurar COPIA=copias/<fichero>"; exit 1; }
	docker compose stop ingest
	docker compose exec copias restaurar $(notdir $(COPIA)); resultado=$$?; \
		docker compose up -d && exit $$resultado

reset-db: ## Parar y BORRAR los datos
	docker compose down -v

desplegar: ## En el servidor: traer lo último de main y levantarlo
	git pull --ff-only
	$(MAKE) up

install: ## Instalar las dependencias de Python y de la web
	uv sync
	cd frontend && npm ci

dev: ## Servir la web en http://localhost:5173, que se recarga al guardar
	cd frontend && npm run dev

check: lint test ## Comprobarlo todo antes de subir un cambio

lint: ## Comprobar estilo y tipos
	uv run ruff check . && uv run ruff format --check . && uv run basedpyright
	cd frontend && npm run lint && npm run typecheck

test: ## Pasar los tests de Python y de la web
	uv run pytest
	cd frontend && npm test
