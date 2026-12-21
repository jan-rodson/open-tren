#!/usr/bin/env python3
"""Descarga y descomprime artifacts de GitHub Actions."""

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path


def descargar_artifact(artifact_name: str, dest_dir: Path) -> None:
    """Descarga un artifact de GitHub.

    Args:
        artifact_name: Nombre del artifact a descargar.
        dest_dir: Directorio donde descomprimir.
    """
    print(f"Descargando {artifact_name}...")

    result = subprocess.run(
        ["gh", "run", "download", "-n", artifact_name, "-D", str(dest_dir)],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print(f"Error descargando artifact: {result.stderr}")
        sys.exit(1)

    print(f"Descargado en {dest_dir}")

    for zip_file in dest_dir.glob("*.zip"):
        print(f"Descomprimiendo {zip_file}...")
        with zipfile.ZipFile(zip_file, "r") as zf:
            zf.extractall(dest_dir)
        zip_file.unlink()
        print(f"Descomprimido y eliminado {zip_file}")


def listar_artifacts() -> list[str]:
    """Lista artifacts disponibles."""
    result = subprocess.run(
        ["gh", "run", "list", "--json", "name,databaseId"],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        print(f"Error listando artifacts: {result.stderr}")
        return []

    import json

    runs = json.loads(result.stdout)
    artifacts = set()

    for run in runs:
        name = run.get("name", "")
        if name:
            artifacts.add(name)

    return sorted(artifacts)


def main():
    parser = argparse.ArgumentParser(
        description="Descarga y descomprime artifacts de GitHub Actions"
    )
    parser.add_argument(
        "artifact_name",
        nargs="?",
        help="Nombre del artifact a descargar",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Lista artifacts disponibles",
    )
    parser.add_argument(
        "--dest",
        type=str,
        default="data/raw/",
        help="Directorio destino (default: data/raw/)",
    )
    parser.add_argument(
        "--repo",
        type=str,
        default=None,
        help="Repositorio (default: detección automática)",
    )
    args = parser.parse_args()

    dest_dir = Path(args.dest)
    dest_dir.mkdir(parents=True, exist_ok=True)

    if args.list:
        artifacts = listar_artifacts()
        if not artifacts:
            print("No se encontraron artifacts")
            return
        print("Artifacts disponibles:")
        for a in artifacts:
            print(f"  - {a}")
        return

    if not args.artifact_name:
        parser.print_help()
        return

    if args.repo:
        result = subprocess.run(
            ["gh", "repo", "set-default", args.repo],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"Error configurando repo: {result.stderr}")
            sys.exit(1)

    descargar_artifact(args.artifact_name, dest_dir)


if __name__ == "__main__":
    main()
