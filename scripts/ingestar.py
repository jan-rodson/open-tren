"""Proceso de fondo: ejecuta las capturas de forma periódica (contenedor `ingest`)."""

import asyncio

from src.pipeline.scheduler import ejecutar_programa

if __name__ == "__main__":
    asyncio.run(ejecutar_programa())
