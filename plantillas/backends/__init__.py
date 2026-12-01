# -*- coding: utf-8 -*-
"""Backends declarativos no-WordML (LaTeX, Typst y futuros formatos como presentaciones)."""
from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import backend_latex, backend_typst

__all__ = ["backend_latex", "backend_typst"]

_SUBMODULOS = set(__all__)


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        return importlib.import_module(f".{nombre}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
