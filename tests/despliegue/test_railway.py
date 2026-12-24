"""Tests de la configuración de Railway, que repite las versiones de `compose.yaml`."""

import re
from pathlib import Path

RAIZ = Path(__file__).parent.parent.parent


def test_las_imagenes_son_las_de_compose():
    """Given: compose.yaml. When: se mira lo que usa Railway. Then: son las mismas versiones."""
    compose = (RAIZ / "compose.yaml").read_text()
    (postgres,) = re.findall(r"image: (supabase/postgres:\S+)", compose)
    (postgrest,) = re.findall(r"image: (postgrest/postgrest:\S+)", compose)
    dockerfile = (RAIZ / "deploy/supabase/Dockerfile").read_text()
    servicios = (RAIZ / ".railway/railway.ts").read_text()

    assert f"FROM {postgres}\n" in dockerfile
    assert f'image("{postgrest}")' in servicios
