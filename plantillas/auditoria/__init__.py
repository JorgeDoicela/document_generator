# -*- coding: utf-8 -*-
"""Auditoría de rúbricas, gestión de fichas/esqueletos y verificación real de citas bibliográficas."""
from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import comprobar, esqueleto, ficha, rubrica, verificador_citas

__all__ = ["comprobar", "esqueleto", "ficha", "rubrica", "verificador_citas"]

_SUBMODULOS = set(__all__)


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        return importlib.import_module(f".{nombre}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
