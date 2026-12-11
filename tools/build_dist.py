#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =========================================================================
# Plugin: igz_soapbubble
# Arquivo: tools/build_dist.py
# Descrição: Gera o arquivo de distribuição (ZIP) do plugin e imprime o
#            SHA-256 que deve constar na ficha do catálogo
#            (ingelibre/ingetrazo-extensions ▸ extensions/<id>.toml).
#
# Uso:
#     python tools/build_dist.py                 # usa a versão padrão
#     python tools/build_dist.py --version 1.0.1 # outra versão
#
# O ZIP é determinístico (mesmos bytes em qualquer máquina): nomes com "/",
# ordem alfabética, data fixa e permissões fixas. Assim o SHA-256 publicado
# pode ser conferido por qualquer pessoa que reconstrua o pacote.
#
# Regras do IngeTrazo (core/extension_manager.py) que este script valida:
#   - o ZIP deve conter UMA pasta de plugin com __init__.py;
#   - nenhum caminho pode ter barra invertida, ":" , ser absoluto ou ter "..".
# =========================================================================
"""Build the installable ZIP of the plugin and report its SHA-256."""

from __future__ import annotations

import argparse
import hashlib
import sys
import zipfile
from pathlib import Path

#: Nome da pasta do plugin: precisa ser igual ao `id` da ficha do catálogo.
PLUGIN_DIR_NAME = "igz_soapbubble"
#: Versão usada quando --version não é informado (igual à da ficha .toml).
DEFAULT_VERSION = "1.0.1"
#: Repositório que hospeda o pacote (usado só para imprimir as URLs).
REPOSITORY = "https://github.com/em-rezende/Ingetrazo-igz-soapbubble"

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / PLUGIN_DIR_NAME
DIST = ROOT / "dist"

EXCLUDED_DIRS = {"__pycache__", ".git", ".idea", ".vscode"}
EXCLUDED_FILES = {"thumbs.db", "desktop.ini", ".ds_store"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo"}
FIXED_TIMESTAMP = (2026, 1, 1, 0, 0, 0)

#: Arquivos de texto vao para o ZIP com finais de linha LF, como o Git os
#: guarda (.gitattributes). Assim o SHA-256 publicado pode ser reconstruido
#: em qualquer sistema, com CRLF ou LF na pasta de trabalho.
TEXT_SUFFIXES = {".py", ".json", ".svg", ".toml", ".md", ".txt", ".cfg",
                 ".ini", ".yml", ".yaml"}


#: Limite do catálogo (tools/catalog.py do repositório das extensões).
MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024



def plugin_files() -> list[tuple[Path, Path]]:
    """Return the files of the plugin package, sorted and filtered."""
    if not SOURCE.is_dir():
        raise SystemExit(f"Pasta do plugin nao encontrada: {SOURCE}")

    files: list[tuple[Path, Path]] = []
    for path in sorted(SOURCE.rglob("*"), key=lambda p: p.as_posix()):
        if not path.is_file():
            continue
        rel = path.relative_to(SOURCE)
        if any(part in EXCLUDED_DIRS for part in rel.parts[:-1]):
            continue
        if path.name.lower() in EXCLUDED_FILES:
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        files.append((path, rel))
    return files


def payload(path: Path) -> bytes:
    """Return the bytes to store: LF line endings for text files."""
    data = path.read_bytes()
    if path.suffix.lower() in TEXT_SUFFIXES:
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return data


def build(version: str) -> Path:
    """Write dist/<plugin>-<version>.zip and return its path."""
    DIST.mkdir(exist_ok=True)
    target = DIST / f"{PLUGIN_DIR_NAME}-{version}.zip"

    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=9) as archive:
        for path, rel in plugin_files():
            info = zipfile.ZipInfo(f"{PLUGIN_DIR_NAME}/{rel.as_posix()}",
                                   FIXED_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3          # Unix: bytes iguais em qualquer SO
            info.external_attr = 0o100644 << 16
            archive.writestr(info, payload(path))
    return target



def verify(target: Path) -> None:
    """Check the ZIP against the rules IngeTrazo applies when installing."""
    with zipfile.ZipFile(target) as archive:
        members = [info for info in archive.infolist() if not info.is_dir()]

    problems: list[str] = []
    roots: set[str] = set()
    for info in members:
        name = info.filename
        if "\\" in name or ":" in name:
            problems.append(f"caminho inseguro: {name}")
            continue
        parts = name.split("/")
        if any(part in ("", ".", "..") for part in parts):
            problems.append(f"caminho inseguro: {name}")
            continue
        if parts[0] != PLUGIN_DIR_NAME:
            problems.append(
                f"arquivo fora da pasta {PLUGIN_DIR_NAME}/: {name}")
            continue
        roots.add(parts[0])

    names = {info.filename for info in members}
    if len(roots) != 1:
        problems.append(f"o ZIP deve conter uma unica pasta: {sorted(roots)}")
    if f"{PLUGIN_DIR_NAME}/__init__.py" not in names:
        problems.append(f"falta {PLUGIN_DIR_NAME}/__init__.py na raiz do ZIP")

    size = target.stat().st_size
    if size > MAX_DOWNLOAD_BYTES:
        problems.append(f"o ZIP tem {size} bytes; o catalogo aceita ate "
                        f"{MAX_DOWNLOAD_BYTES}")


def sha256_of(path: Path) -> str:
    """Return the SHA-256 of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    """Build the package, validate it and print the catalog fields."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", default=DEFAULT_VERSION,
                        help=f"versao do pacote (padrao: {DEFAULT_VERSION})")
    args = parser.parse_args(argv)

    target = build(args.version)
    verify(target)

    with zipfile.ZipFile(target) as archive:
        count = len([i for i in archive.infolist() if not i.is_dir()])
    digest = sha256_of(target)
    size = target.stat().st_size
    tag = f"v{args.version}"

    print(f"Pacote  : {target}")
    print(f"Arquivos: {count}   Tamanho: {size} bytes")
    print(f"sha256  : {digest}")
    print()
    print(f"Ficha do catalogo (publish/extensions/{PLUGIN_DIR_NAME}.toml):")
    print(f'  version  = "{args.version}"')
    print(f'  download = "{REPOSITORY}/releases/download/{tag}/{target.name}"')
    print(f'  sha256   = "{digest}"')
    print()
    print("Confira o hash do arquivo baixado com:")
    print(f'  certutil -hashfile "{target.name}" SHA256')
    return 0


if __name__ == "__main__":
    sys.exit(main())


    if problems:
        raise SystemExit("ZIP invalido para o catalogo:\n  - "
                         + "\n  - ".join(problems))
