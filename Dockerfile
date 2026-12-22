# Imagen de la ingesta: Python con uv, el código y las migraciones.
# La usan los servicios `ingest` y `migrate` de compose.yaml.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1

COPY --from=ghcr.io/astral-sh/uv:0.9.24 /uv /uvx /bin/

WORKDIR /app

# Las dependencias van primero: esa capa se reaprovecha entre builds.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# uv instala las dependencias en /app/.venv: `python` debe ser el de ese entorno.
ENV PATH="/app/.venv/bin:$PATH"

COPY src ./src
COPY scripts ./scripts
COPY supabase ./supabase

# El volumen de la ingesta hereda el dueño de esta carpeta: sin ella sería de root.
RUN useradd --create-home --uid 10001 app && install -d -o app /app/data
USER app

CMD ["python", "scripts/ingestar.py"]
