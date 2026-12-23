"""Tests de la configuración de Railway, que repite las versiones de `compose.yaml`."""

import re
from pathlib import Path

RAIZ = Path(__file__).parent.parent.parent


def test_las_imagenes_son_las_de_compose() -> None:
    # Given: las imágenes de la base y de PostgREST que se usan en local
    compose = (RAIZ / "compose.yaml").read_text()
    (postgres,) = re.findall(r"image: (supabase/postgres:\S+)", compose)
    (postgrest,) = re.findall(r"image: (postgrest/postgrest:\S+)", compose)

    # When: se lee lo que se despliega en Railway
    dockerfile = (RAIZ / "deploy/supabase/Dockerfile").read_text()
    servicios = (RAIZ / ".railway/railway.ts").read_text()

    # Then: son las mismas versiones
    assert f"FROM {postgres}\n" in dockerfile
    assert f'image("{postgrest}")' in servicios
