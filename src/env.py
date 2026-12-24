"""Crea `.env` a partir de `.env.example`, con una contraseña al azar para la base.

Uso: `python3 -m src.env [destino]`. Solo necesita la biblioteca estándar: en un servidor no hace
falta instalar nada más.
"""

import secrets
import sys
from pathlib import Path

RAIZ = Path(__file__).parent.parent


def generar_env(destino: Path) -> None:
    """Escribe `destino`, que solo puede leer su dueño.

    Raises:
        FileExistsError: Si ya existe. No se pisa: su contraseña es la única que abre la base.
    """
    plantilla = (RAIZ / ".env.example").read_text(encoding="utf-8")
    contrasena = f"POSTGRES_PASSWORD={secrets.token_hex(24)}\n"
    destino.touch(mode=0o600, exist_ok=False)
    destino.write_text(plantilla.replace("POSTGRES_PASSWORD=\n", contrasena), encoding="utf-8")


if __name__ == "__main__":
    ruta = Path(sys.argv[1]) if sys.argv[1:] else RAIZ / ".env"
    try:
        generar_env(ruta)
    except FileExistsError:
        sys.exit(f"{ruta} ya existe: no se toca")
    print(f"Creado {ruta}")
