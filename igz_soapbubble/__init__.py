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
import types

_HERE = os.path.dirname(os.path.abspath(__file__))
_CORE_DIR = os.path.join(_HERE, "core")
# Nome privado do pacote: os módulos de core/ são carregados daqui, então o
# plugin nunca ocupa um nome genérico de topo em `sys.modules` (como "dialogs"),
# que outra extensão poderia querer para si.
_PACKAGE_NAME = "_igz_soapbubble_core"


def _register_private_package():
    """Registra o pacote privado que dá nome aos módulos de `core/`."""
    pkg = sys.modules.get(_PACKAGE_NAME)
    if pkg is None:
        pkg = types.ModuleType(_PACKAGE_NAME)
        pkg.__package__ = _PACKAGE_NAME
        sys.modules[_PACKAGE_NAME] = pkg
    pkg.__path__ = [_CORE_DIR]
    return pkg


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
_package_mod = _register_private_package()

_dialogs_mod = _load_module_from_file(
    _PACKAGE_NAME + ".dialogs",
    os.path.join(_CORE_DIR, "dialogs.py"),
)
_package_mod.dialogs = _dialogs_mod

_core_mod = _load_module_from_file(
    _PACKAGE_NAME + ".igz_soapbubble",
    os.path.join(_CORE_DIR, "igz_soapbubble.py"),
)
_package_mod.igz_soapbubble = _core_mod

# Ponto de entrada do plugin. Precisa ser uma função `setup(app)` definida
# neste arquivo: é isso que o IngeTrazo chama ao carregar o plugin e o que a
# verificação automática do catálogo de extensões (tools/catalog.py)
# procura no `__init__.py` do pacote. A implementação fica em core/.
def setup(app):
    """Registra a barra de ferramentas do Soap Bubble no IngeTrazo."""
    return _core_mod.setup(app)


__all__ = ["setup"]
