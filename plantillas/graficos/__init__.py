# -*- coding: utf-8 -*-
"""Componentes gráficos y renderizadores a 300 DPI (terminales, tarjetas académicas y diagramas)."""
from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import visual

__all__ = ["visual"]

_SUBMODULOS = set(__all__)


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        return importlib.import_module(f".{nombre}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
