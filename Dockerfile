# Imagen de Python: la usan `migrate`, `ingest` y `mcp`, cada uno con su orden (compose.yaml).
FROM python:3.15-slim

ENV PYTHONPATH=/app \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY --from=ghcr.io/astral-sh/uv:0.9.24 /uv /bin/

WORKDIR /app

# Las dependencias van primero: esa capa se reaprovecha entre builds.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# `python` es el de las dependencias.
ENV PATH="/app/.venv/bin:$PATH"

COPY src ./src
COPY supabase ./supabase

# El volumen de la ingesta hereda el dueño de esta carpeta: sin ella sería de root.
RUN useradd --create-home --uid 10001 app && install -d -o app /app/data
USER app

CMD ["python", "-m", "src.pipeline.scheduler"]
