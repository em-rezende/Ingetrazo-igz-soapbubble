# -*- coding: utf-8 -*-
# =========================================================================
# Plugin: igz_soapbubble
# Arquivo: __init__.py (raiz do plugin)
# Caminho: C:\Users\Ezequiel\AppData\Roaming\IngeTrazo\plugins\igz_soapbubble\__init__.py
# Descrição: Ponto de entrada do plugin IGZ Soap Bubble para o IngeTrazo.
# =========================================================================
"""IGZ Soap Bubble Plugin - Entry point for IngeTrazo."""

import importlib.util
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.join(_HERE, "core")


def _load_module_from_file(module_name, file_path):
    if module_name in sys.modules:
        del sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Não foi possível criar spec para {module_name} em {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


# Carrega dialogs e core garantindo nomes consistentes no sys.modules
_dialogs_mod = _load_module_from_file(
    "_igz_soapbubble_core.dialogs",
    os.path.join(_CORE_DIR, "dialogs.py"),
)
sys.modules["dialogs"] = _dialogs_mod

_core_mod = _load_module_from_file(
    "_igz_soapbubble_core.igz_soapbubble",
    os.path.join(_CORE_DIR, "igz_soapbubble.py"),
)

# Ponto de entrada do plugin. Precisa ser uma função `setup(app)` definida
# neste arquivo: é isso que o IngeTrazo chama ao carregar o plugin e o que a
# verificação automática do catálogo de extensões (tools/catalog.py)
# procura no `__init__.py` do pacote. A implementação fica em core/.
def setup(app):
    """Registra a barra de ferramentas do Soap Bubble no IngeTrazo."""
    return _core_mod.setup(app)


__all__ = ["setup"]
