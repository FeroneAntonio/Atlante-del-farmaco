#!/usr/bin/env python3
"""Crea lo ZIP didattico dal checkout e dai materiali originali del corso."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SQL_REQUIRED = {
    "01_ddl.sql", "02_caricamento.sql", "03_trigger.sql",
    "04_procedure.sql", "05_query.sql",
}
PRIVATE_SUFFIXES = {".key", ".pem", ".p12", ".dmp", ".wav", ".mp3", ".mp4"}


def project_files():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    for name in tracked.decode().split("\0"):
        if not name or name == "README.md":
            continue
        path = Path(name)
        if path.name == ".env" or path.suffix.lower() in PRIVATE_SUFFIXES:
            raise ValueError(f"File fuori dal perimetro di consegna: {name}")
        source = ROOT / path
        if not source.is_file() or source.is_symlink():
            raise ValueError(f"File del checkout non disponibile: {name}")
        if path.parts[0] in ("sql", "assistente"):
            destination = name
        elif name in ("relazione.pdf", "relazione-dettagliata.pdf"):
            destination = f"RELAZIONE/{name}"
        else:
            destination = f"CODICE/{name}"
        yield destination, source


def course_files(materials):
    datasets = sorted((materials / "Datasets").glob("*.csv"))
    acts = sorted((materials / "Delibere Regionali").rglob("*"))
    pdfs = [path for path in acts if path.is_file() and path.suffix.lower() == ".pdf"]
    if len(datasets) != 17 or not pdfs:
        raise ValueError("Servono i 17 CSV e i PDF regionali originali. Eseguire manage.py prepare.")
    for path in datasets + pdfs:
        if path.is_symlink() or not path.resolve().is_relative_to(materials.resolve()):
            raise ValueError(f"Provenienza del materiale non valida: {path.name}")
        yield f"CODICE/data/materiali/{path.relative_to(materials).as_posix()}", path


def delivery_readme(group):
    return f"""# Atlante del farmaco · Consegna del gruppo {group}

Corso di Basi di Dati · A.A. 2026/2027 · Appello del 17 dicembre

Alfonso De Falco, Nello Ferraiuolo, Antonio Ferone, Andriy Hnylianskyy e Luigi Panariello

| Materiale | Dove si trova |
|---|---|
| SQL Oracle | [Cartella sql](sql/README.md) |
| Dashboard, applicazione e dati originali | [Codice e istruzioni di avvio](CODICE/README.md) |
| Relazione | [Sintetica per la consegna](RELAZIONE/relazione.pdf) · [Dettagliata](RELAZIONE/relazione-dettagliata.pdf) |
| Parte facoltativa | [Assistente](assistente/README.md) · [Implementazione](CODICE/health/assistant.py) |
| Presentazione | [Copione sincronizzato con le slide](CODICE/docs/presentazione/Atlante-del-farmaco-copione-cinque-voci.pdf) |

Estrarre lo ZIP mantenendo affiancate le cartelle. Il manifesto contiene l’impronta SHA-256 dei file consegnati.
"""


def code_readme():
    source = (ROOT / "README.md").read_text()
    source = source.replace("python scripts/manage.py prepare --archive /percorso/Health.zip\n", "")
    source = source.replace("Il file Compose avvia Oracle in locale.",
                            "Il file Compose avvia Oracle in locale. I materiali del corso sono già in data/materiali/. Eseguire i comandi da CODICE.")
    source = source.split("## Consegna\n", 1)[0]
    return (source.replace("(sql/README.md)", "(../sql/README.md)")
                  .replace("(relazione.pdf)", "(../RELAZIONE/relazione.pdf)")
                  .replace("(relazione-dettagliata.pdf)", "(../RELAZIONE/relazione-dettagliata.pdf)")
                  .replace("(assistente/)", "(../assistente/README.md)"))


def archive_content(name, source):
    content = source.read_bytes()
    if name == "sql/README.md":
        content = content.replace(b"../docs/", b"../CODICE/docs/")
    if name.startswith("CODICE/docs/presentazione/") and source.suffix == ".md":
        content = content.replace(b"](../../sql/", b"](../../../sql/")
        content = content.replace(b"](../../relazione.pdf)", b"](../../../RELAZIONE/relazione.pdf)")
    return content


def package(group, materials):
    label = f"gruppo_{group}_Health"
    files = dict(project_files())
    files.update(course_files(materials))
    required = {f"sql/{name}" for name in SQL_REQUIRED} | {
        "RELAZIONE/relazione.pdf", "RELAZIONE/relazione-dettagliata.pdf", "CODICE/health/static/analisi.html",
        "CODICE/health/static/app.js", "assistente/README.md",
    }
    if missing := required - files.keys():
        raise ValueError(f"Consegna incompleta: {', '.join(sorted(missing))}")

    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / (label + ".zip")
    with NamedTemporaryFile(dir=dist, suffix=".zip", delete=False) as handle:
        temporary = Path(handle.name)
    manifest = {}
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as archive:
            for name, source in sorted(files.items()):
                content = archive_content(name, source)
                archive.writestr(f"{label}/{name}", content)
                manifest[name] = sha256(content).hexdigest()
            for name, text in (("README.md", delivery_readme(group)), ("CODICE/README.md", code_readme())):
                content = text.encode("utf-8")
                archive.writestr(f"{label}/{name}", content)
                manifest[name] = sha256(content).hexdigest()
            archive.writestr(f"{label}/manifest-sha256.json", json.dumps(manifest, indent=2))
        with ZipFile(temporary) as archive:
            if corrupt := archive.testzip():
                raise RuntimeError(f"Voce ZIP non integra: {corrupt}")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gruppo", required=True)
    parser.add_argument("--materiali", type=Path, default=ROOT / "data/materiali")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", args.gruppo):
        parser.error("Nome gruppo: lettere, numeri, underscore o trattino")
    package(args.gruppo, args.materiali)


if __name__ == "__main__":
    main()
