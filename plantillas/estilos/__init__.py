# -*- coding: utf-8 -*-
"""Gestión de identidad visual, temas documentales (presets y JSON), extracción y vistas previas."""
from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import extractor_tema, preview_tema, temas

__all__ = ["extractor_tema", "preview_tema", "temas"]

_SUBMODULOS = set(__all__)


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        return importlib.import_module(f".{nombre}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
