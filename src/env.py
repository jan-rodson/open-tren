"""Crea el fichero `.env` del despliegue a partir de `.env.example` con claves generadas.

Las variables cuyo valor en `.env.example` es `cambiar` se sustituyen por un valor
aleatorio. `ANON_KEY` y `SERVICE_ROLE_KEY` son JWT HS256 firmados con el `JWT_SECRET`
generado, que es el formato que espera Supabase auto-alojado.

Uso::

    python scripts/gen_env.py            # crea .env (no pisa uno existente)
    python scripts/gen_env.py --force    # reemplaza .env existente
"""

import argparse
import base64
import hashlib
import hmac
import json
import secrets
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parent.parent
PLANTILLA = RAIZ / ".env.example"
DESTINO = RAIZ / ".env"
MARCADOR = "cambiar"

#: Años de validez de las claves anónima y de servicio.
ANIOS_VALIDEZ_CLAVES = 10


def _aleatorio(n_bytes: int) -> str:
    """Texto en hexadecimal con `n_bytes` de entropía."""
    return secrets.token_hex(n_bytes)


def _jwt(secreto: str, rol: str) -> str:
    """Crea un JWT HS256 con el rol indicado, firmado con `secreto`."""

    def b64(datos: bytes) -> str:
        return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")

    cabecera = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    ahora = int(time.time())
    payload = b64(
        json.dumps(
            {
                "role": rol,
                "iss": "open-tren",
                "iat": ahora,
                "exp": ahora + ANIOS_VALIDEZ_CLAVES * 365 * 24 * 3600,
            },
            separators=(",", ":"),
        ).encode()
    )
    firma = hmac.new(secreto.encode(), f"{cabecera}.{payload}".encode(), hashlib.sha256).digest()
    return f"{cabecera}.{payload}.{b64(firma)}"


def generar_env(plantilla: Path = PLANTILLA, destino: Path = DESTINO, force: bool = False) -> bool:
    """Escribe `destino` a partir de `plantilla` rellenando los valores `cambiar`.

    Args:
        plantilla: Archivo `.env.example`.
        destino: Archivo `.env` a crear.
        force: Si se reemplaza un `destino` que ya existe.

    Returns:
        True si se ha creado el archivo, False si ya existía y no se ha tocado.
    """
    if destino.exists() and not force:
        return False

    texto = plantilla.read_text(encoding="utf-8")
    jwt_secret = _aleatorio(32)

    generadores = {
        "POSTGRES_PASSWORD": lambda: _aleatorio(24),
        "JWT_SECRET": lambda: jwt_secret,
        "ANON_KEY": lambda: _jwt(jwt_secret, "anon"),
        "SERVICE_ROLE_KEY": lambda: _jwt(jwt_secret, "service_role"),
        "SECRET_KEY_BASE": lambda: _aleatorio(64),
        "VAULT_ENC_KEY": lambda: _aleatorio(16),
        "PG_META_CRYPTO_KEY": lambda: _aleatorio(24),
        "DASHBOARD_PASSWORD": lambda: _aleatorio(12),
        "POOLER_TENANT_ID": lambda: _aleatorio(12),
        "S3_PROTOCOL_ACCESS_KEY_ID": lambda: _aleatorio(16),
        "S3_PROTOCOL_ACCESS_KEY_SECRET": lambda: _aleatorio(32),
    }

    lineas: list[str] = []
    for linea in texto.splitlines():
        clave, separador, valor = linea.partition("=")
        if separador and valor.strip() == MARCADOR:
            if clave not in generadores:
                raise ValueError(f"No sé cómo generar un valor para {clave}")
            linea = f"{clave}={generadores[clave]()}"
        lineas.append(linea)

    destino.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    destino.chmod(0o600)
    return True


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada del comando."""
    parser = argparse.ArgumentParser(description="Crea .env con claves generadas")
    parser.add_argument("--force", action="store_true", help="Reemplaza .env si ya existe")
    parser.add_argument("--plantilla", type=Path, default=PLANTILLA)
    parser.add_argument("--salida", type=Path, default=DESTINO)
    args = parser.parse_args(argv)

    creado = generar_env(args.plantilla, args.salida, force=args.force)
    if creado:
        print(f"Creado {args.salida} con claves generadas.")
    else:
        print(f"{args.salida} ya existe; usa --force para reemplazarlo.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
