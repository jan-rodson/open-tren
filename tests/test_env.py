"""Tests de la generación del fichero .env del despliegue."""

import base64
import hashlib
import hmac
import json
from pathlib import Path

import pytest
from dotenv import dotenv_values

from src.env import PLANTILLA, generar_env, main


def _jwt_payload(token: str) -> dict[str, object]:
    def b64(datos: str) -> bytes:
        return base64.urlsafe_b64decode(datos + "=" * (-len(datos) % 4))

    return json.loads(b64(token.split(".")[1]))


def _firma_valida(token: str, secreto: str) -> bool:
    cabecera, payload, firma = token.split(".")

    def b64(datos: bytes) -> str:
        return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")

    esperada = b64(
        hmac.new(secreto.encode(), f"{cabecera}.{payload}".encode(), hashlib.sha256).digest()
    )
    return hmac.compare_digest(esperada, firma)


def _leer(ruta: Path) -> dict[str, str]:
    valores: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea and not linea.startswith("#") and "=" in linea:
            clave, _, valor = linea.partition("=")
            valores[clave] = valor
    return valores


def _plantilla_minima(ruta: Path) -> Path:
    ruta.write_text(
        "POSTGRES_PASSWORD=cambiar\nJWT_SECRET=cambiar\nANON_KEY=cambiar\n"
        "SERVICE_ROLE_KEY=cambiar\nFRONTEND_PORT=8080\n# comentario\n",
        encoding="utf-8",
    )
    return ruta


def test_generar_env_rellena_los_marcadores(tmp_path: Path):
    """Given: una plantilla con marcadores. When: se genera. Then: ningún valor queda por cambiar."""
    plantilla = _plantilla_minima(tmp_path / "plantilla")
    destino = tmp_path / ".env"

    assert generar_env(plantilla, destino) is True

    valores = _leer(destino)
    assert "cambiar" not in valores.values()
    assert valores["FRONTEND_PORT"] == "8080"
    assert len(valores["POSTGRES_PASSWORD"]) == 48


def test_generar_env_firma_las_claves_con_el_secreto(tmp_path: Path):
    """Given: JWT_SECRET generado. When: se crean las claves. Then: son JWT HS256 válidos."""
    plantilla = _plantilla_minima(tmp_path / "plantilla")
    destino = tmp_path / ".env"
    generar_env(plantilla, destino)

    valores = _leer(destino)
    anon = _jwt_payload(valores["ANON_KEY"])
    servicio = _jwt_payload(valores["SERVICE_ROLE_KEY"])

    assert anon["role"] == "anon"
    assert servicio["role"] == "service_role"
    assert _firma_valida(valores["ANON_KEY"], valores["JWT_SECRET"])
    assert _firma_valida(valores["SERVICE_ROLE_KEY"], valores["JWT_SECRET"])
    assert not _firma_valida(valores["ANON_KEY"], "otro secreto")


def test_generar_env_no_pisa_un_archivo_existente(tmp_path: Path):
    """Given: un .env que ya existe. When: se genera sin --force. Then: no se toca."""
    plantilla = _plantilla_minima(tmp_path / "plantilla")
    destino = tmp_path / ".env"
    destino.write_text("ORIGINAL=1\n", encoding="utf-8")

    assert generar_env(plantilla, destino) is False
    assert destino.read_text(encoding="utf-8") == "ORIGINAL=1\n"


def test_generar_env_force_reemplaza(tmp_path: Path):
    """Given: un .env que ya existe. When: se genera con force. Then: se reemplaza."""
    plantilla = _plantilla_minima(tmp_path / "plantilla")
    destino = tmp_path / ".env"
    destino.write_text("ORIGINAL=1\n", encoding="utf-8")

    assert generar_env(plantilla, destino, force=True) is True
    assert "ORIGINAL" not in destino.read_text(encoding="utf-8")


def test_generar_env_crea_el_archivo_solo_para_el_dueno(tmp_path: Path):
    """Given: un .env generado. When: se mira el modo. Then: 0600."""
    plantilla = _plantilla_minima(tmp_path / "plantilla")

    generar_env(plantilla, tmp_path / ".env")

    assert ((tmp_path / ".env").stat().st_mode & 0o777) == 0o600


def test_generar_env_marcador_sin_generador_lanza_error(tmp_path: Path):
    """Given: un marcador para el que no hay generador. When: se genera. Then: ValueError."""
    plantilla = tmp_path / "plantilla"
    plantilla.write_text("DESCONOCIDO=cambiar\n", encoding="utf-8")

    with pytest.raises(ValueError, match="DESCONOCIDO"):
        generar_env(plantilla, tmp_path / ".env")


def test_generar_env_con_la_plantilla_del_repo(tmp_path: Path):
    """Given: el .env.example real. When: se genera. Then: todos los marcadores tienen valor."""
    destino = tmp_path / ".env"

    generar_env(PLANTILLA, destino)

    valores = _leer(destino)
    assert "cambiar" not in valores.values()
    assert valores["POSTGRES_HOST"] == "db"


def test_env_generado_basta_para_la_ingesta_manual(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Given: un .env recién generado. When: lo lee un script. Then: apunta a la API local."""
    for variable in ("API_PORT", "SERVICE_ROLE_KEY"):
        monkeypatch.delenv(variable, raising=False)
    generar_env(PLANTILLA, tmp_path / ".env")

    valores = dotenv_values(tmp_path / ".env")

    assert valores["SUPABASE_URL"] == "http://localhost:8000"
    assert valores["SUPABASE_KEY"] == valores["SERVICE_ROLE_KEY"]


def test_main_crea_env_y_devuelve_cero(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Given: --plantilla y --salida. When: se ejecuta el comando. Then: crea el fichero."""
    plantilla = _plantilla_minima(tmp_path / "plantilla")

    codigo = main(["--plantilla", str(plantilla), "--salida", str(tmp_path / ".env")])

    assert codigo == 0
    assert "Creado" in capsys.readouterr().out


def test_main_sin_force_sobre_existente_devuelve_uno(tmp_path: Path):
    """Given: un .env existente. When: se ejecuta sin --force. Then: código 1."""
    plantilla = _plantilla_minima(tmp_path / "plantilla")
    destino = tmp_path / ".env"
    destino.write_text("A=1\n", encoding="utf-8")

    assert main(["--plantilla", str(plantilla), "--salida", str(destino)]) == 1
