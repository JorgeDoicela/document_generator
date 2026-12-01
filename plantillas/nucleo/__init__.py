# -*- coding: utf-8 -*-
"""Núcleo base agnóstico del motor: plataforma, configuración, protocolo de motores, bibliografía e IR."""
from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import bibliografia, config, fuentes_comunes, ir_documento, motor_base, plataforma

__all__ = [
    "bibliografia",
    "config",
    "fuentes_comunes",
    "ir_documento",
    "motor_base",
    "plataforma",
]

_SUBMODULOS = set(__all__)


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        return importlib.import_module(f".{nombre}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
