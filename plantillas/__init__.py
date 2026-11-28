# -*- coding: utf-8 -*-
"""Paquete principal del framework documental rubric-driven.

Usa carga perezosa de submódulos (PEP 562) para que importar componentes ligeros
(`config`, `tablas_docx`, `tareas`) no cargue dependencias opcionales o pesadas
como `Pillow` o `python-docx` hasta que sean realmente necesarias.
"""
from __future__ import annotations

import importlib
from importlib.metadata import PackageNotFoundError, version
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import (
        apa_docx,
        backend_latex,
        backend_typst,
        bibliografia,
        bloques,
        config,
        extractor_tema,
        formato_institucional,
        fuentes_comunes,
        ir_documento,
        markdown_docx,
        motor_base,
        omml,
        openxml_utils,
        preview_tema,
        tablas_docx,
        temas,
    )

try:
    __version__ = version("document-generator")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "1.0.0"

__all__ = [
    "__version__",
    "apa_docx",
    "backend_latex",
    "backend_typst",
    "bibliografia",
    "bloques",
    "config",
    "extractor_tema",
    "formato_institucional",
    "fuentes_comunes",
    "ir_documento",
    "markdown_docx",
    "motor_base",
    "omml",
    "openxml_utils",
    "preview_tema",
    "tablas_docx",
    "temas",
]

_SUBMODULOS = set(__all__) - {"__version__"}


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        modulo = importlib.import_module(f".{nombre}", __name__)
        globals()[nombre] = modulo
        return modulo
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
