#!/usr/bin/env python3
"""Crea un archivio riproducibile per Teams senza segreti o ambiente virtuale."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gruppo", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", args.gruppo):
        raise ValueError("Nome gruppo: lettere, numeri, underscore o trattino")
    subprocess.run([sys.executable, ROOT / "scripts/report.py", "--gruppo", args.gruppo], check=True)
    label = f"gruppo_{args.gruppo}_Health"
    destination = ROOT / "dist"
    destination.mkdir(exist_ok=True)
    target = destination / f"{label}.zip"
    files = []
    for directory in ("sql", "health", "scripts", "docs", "tests", "data", "assistente", "deploy"):
        files.extend(path for path in (ROOT / directory).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts
                     and path.suffix != ".pyc" and path.name != "Health.zip"
                     and not path.name.startswith(("._", ".DS_Store"))
                     and path.name not in (".env", "farmacie-google-config.json") and ".private." not in path.name
                     and "campaign100" not in path.relative_to(ROOT).parts)
    files.extend(ROOT / name for name in (
        "README.md", "pyproject.toml", "requirements.lock", "Dockerfile",
        "compose.yaml", ".env.example", ".gitignore", "relazione.pdf",
        "HEALTH-PRODUCT-BRIEF.md", "requirements-voice.lock",
    ))
    manifest = {}
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            relative = path.relative_to(ROOT).as_posix()
            manifest[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
            archive.write(path, f"{label}/{relative}")
        archive.writestr(f"{label}/manifest-sha256.json", json.dumps(manifest, indent=2))
    print(target)


if __name__ == "__main__":
    main()
