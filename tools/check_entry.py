#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =========================================================================
# Plugin: igz_soapbubble
# Arquivo: tools/check_entry.py
# Descrição: Confere a ficha do catálogo (publish/extensions/
#            igz_soapbubble.toml) com as MESMAS regras de
#            tools/catalog.py do repositório ingelibre/ingetrazo-extensions,
#            antes de abrir o pull request. Não baixa nada: use --offline
#            when you already trust the fields.
#
# Uso:
#     python tools/check_entry.py            # confere a ficha e o ZIP local
# =========================================================================
"""Validate the catalog entry with the rules the IngeTrazo catalog uses."""

from __future__ import annotations

import ast
import hashlib
import re
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "publish" / "extensions" / "igz_soapbubble.toml"
#: A captura fica em screenshots/ com o mesmo nome que o catálogo usa.
SHOT = ROOT / "screenshots"

ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,47}$")
VERSION_RE = re.compile(r"^\d+(\.\d+){0,3}([.-]?[a-z0-9]+)?$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

LICENCES = {
    "GPL-3.0-only", "GPL-3.0-or-later", "GPL-2.0-or-later",
    "LGPL-2.1-or-later", "LGPL-3.0-only", "LGPL-3.0-or-later",
    "AGPL-3.0-only", "AGPL-3.0-or-later",
    "MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "MPL-2.0",
    "ISC", "Zlib", "0BSD", "Unlicense", "CC0-1.0",
}

TAGS = {
    "architecture", "bim", "structures", "terrain", "drawing", "analysis",
    "import-export", "rendering", "fabrication", "productivity",
    "education", "other",
}

REQUIRED = ("id", "name", "summary", "author", "license", "repository",
            "version", "download", "sha256", "ingetrazo", "tags")
OPTIONAL = ("author_url", "screenshot", "description")
MAX_SHOT = 600 * 1024
MAX_SUMMARY = 240



def load() -> dict:
    """Read the entry TOML."""
    if not ENTRY.is_file():
        raise SystemExit(f"Ficha nao encontrada: {ENTRY}")
    with ENTRY.open("rb") as handle:
        return tomllib.load(handle)


def sha256_of(path: Path) -> str:
    """Return the SHA-256 of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check(entry: dict) -> list[str]:
    """Return the list of problems found in the entry."""
    problems: list[str] = []

    for field in REQUIRED:
        if not entry.get(field):
            problems.append(f"campo obrigatorio ausente ou vazio: {field}")
    for field in entry:
        if field not in REQUIRED and field not in OPTIONAL:
            problems.append(f"campo desconhecido (nao usado pelo catalogo): "
                            f"{field}")

    ident = entry.get("id", "")
    if ident and not ID_RE.match(ident):
        problems.append(f"id invalido: {ident!r} (^[a-z][a-z0-9_]{{1,47}}$)")

    version = entry.get("version", "")
    if version and not VERSION_RE.match(version):
        problems.append(f"version invalida: {version!r}")

    license_ = entry.get("license", "")
    if license_ and license_ not in LICENCES:
        problems.append(f"licenca fora da lista do catalogo: {license_!r}")

    digest = entry.get("sha256", "")
    if digest and not SHA_RE.match(digest):
        problems.append("sha256 deve ter 64 hexadecimais minusculos")

    minimum = entry.get("ingetrazo", "")
    if minimum and not VERSION_RE.match(minimum):
        problems.append(f"ingetrazo invalido: {minimum!r}")

    tags = entry.get("tags") or []
    if not 1 <= len(tags) <= 4:
        problems.append(f"tags: escolha de 1 a 4 (tem {len(tags)})")
    unknown = [tag for tag in tags if tag not in TAGS]
    if unknown:
        problems.append(f"tags fora da lista do catalogo: {unknown}")

    for field, limit in (("name", None), ("summary", MAX_SUMMARY)):
        value = entry.get(field)
        if not isinstance(value, dict):
            problems.append(f"[{field}] deve ser uma tabela de idiomas")
            continue
        bad = [lang for lang in value if lang not in ("es", "en", "pt")]
        if bad:
            problems.append(f"[{field}] idiomas nao usados: {bad}")
        if not value.get("es") and not value.get("en"):
            problems.append(f"[{field}] precisa de es ou en")
        if limit:
            for lang, text in value.items():
                if len(text) > limit:
                    problems.append(
                        f"[{field}].{lang} tem {len(text)} caracteres "
                        f"(maximo {limit})")

    download = entry.get("download", "")
    if download:
        lowered = download.lower()
        if not lowered.startswith("https://"):
            problems.append("download deve ser uma URL https://")
        if not (lowered.endswith(".zip") or lowered.endswith(".py")):
            problems.append("download deve apontar para um .zip ou um .py")
        if "/main/" in lowered or "/master/" in lowered:
            problems.append("download deve usar uma tag ou commit, nunca main")

    shot = entry.get("screenshot")
    if shot:
        path = SHOT / shot
        if not path.is_file():
            problems.append(
                f"captura nao encontrada: screenshots/{shot}")
        elif path.stat().st_size > MAX_SHOT:
            problems.append(
                f"captura com {path.stat().st_size} bytes (maximo {MAX_SHOT})")

    return problems


def _has_entry_point(archive: zipfile.ZipFile, ident: str) -> bool:
    """True when the package declares ``setup(app)`` or a ``Tool`` subclass.

    The catalog reads the code with ``ast`` (it never runs it) and refuses a
    package with no entry point («no setup(app)»); this mirrors that check,
    looking at the package ``__init__.py`` first.
    """
    names = [info.filename for info in archive.infolist()
             if not info.is_dir() and info.filename.endswith(".py")
             and info.filename.startswith(f"{ident}/")]
    names.sort(key=lambda item: item != f"{ident}/__init__.py")

    for name in names:
        try:
            tree = ast.parse(archive.read(name).decode("utf-8"))
        except (SyntaxError, UnicodeDecodeError, ValueError):
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "setup":
                return True
            if isinstance(node, ast.ClassDef):
                bases = [getattr(base, "id", None)
                         or getattr(base, "attr", None)
                         for base in node.bases]
                if "Tool" in bases:
                    return True
    return False


def check_local_package(entry: dict) -> list[str]:
    """Compare the local ZIP in dist/ with the entry, when it exists."""
    name = entry.get("download", "").rsplit("/", 1)[-1]
    package = ROOT / "dist" / name
    if not name or not package.is_file():
        return []
    problems: list[str] = []
    if sha256_of(package) != entry.get("sha256"):
        problems.append(
            f"o sha256 da ficha nao e o de dist/{name}; rode "
            "`python tools/build_dist.py` e copie o valor impresso")
    with zipfile.ZipFile(package) as archive:
        names = [info.filename for info in archive.infolist()
                 if not info.is_dir()]
        has_entry_point = _has_entry_point(archive, entry.get("id", ""))
    if f"{entry.get('id')}/__init__.py" not in names:
        problems.append(
            f"dist/{name} nao tem {entry.get('id')}/__init__.py na raiz")
    if not has_entry_point:
        problems.append(
            f"dist/{name} nao declara `setup(app)` nem uma subclasse de Tool "
            "(o catalogo recusa com «no setup(app)»)")
    return problems



def main() -> int:
    """Check the entry and the local package, and report the problems."""
    entry = load()
    problems = check(entry) + check_local_package(entry)
    if problems:
        print("Ficha com problemas:")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print(f"OK: {ENTRY.name} passa nas regras do catalogo "
          f"(id={entry['id']}, version={entry['version']}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

