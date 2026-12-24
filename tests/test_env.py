"""Tests de la generación de `.env`."""

import re
from pathlib import Path

import pytest

from src.env import generar_env


def test_generar_env_pone_una_contrasena_al_azar(tmp_path: Path):
    """Given: `.env.example`. When: se genera dos veces. Then: dos contraseñas largas y privadas."""
    rutas = [tmp_path / "uno", tmp_path / "otro"]

    for ruta in rutas:
        generar_env(ruta)

    contrasenas = [
        re.findall(r"^POSTGRES_PASSWORD=([0-9a-f]{48})$", ruta.read_text(), re.M) for ruta in rutas
    ]
    assert len(contrasenas[0]) == len(contrasenas[1]) == 1
    assert contrasenas[0] != contrasenas[1]
    assert {ruta.stat().st_mode & 0o777 for ruta in rutas} == {0o600}


def test_generar_env_no_pisa_un_archivo_existente(tmp_path: Path):
    """Given: un `.env` que ya existe. When: se genera. Then: falla y no lo toca."""
    destino = tmp_path / ".env"
    destino.write_text("ORIGINAL=1\n")

    with pytest.raises(FileExistsError):
        generar_env(destino)

    assert destino.read_text() == "ORIGINAL=1\n"
