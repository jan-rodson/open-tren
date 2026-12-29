"""Tests de la configuración de Railway, que repite versiones y opciones de `compose.yaml`."""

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


def test_la_base_arranca_con_las_opciones_de_compose():
    """Given: compose.yaml. When: se mira cómo arranca la base en Railway. Then: con las mismas."""
    compose, railway = (
        set(re.findall(r'"-c", "(.+?)"', (RAIZ / archivo).read_text()))
        for archivo in ("compose.yaml", "deploy/supabase/Dockerfile")
    )

    assert compose
    assert compose <= railway
