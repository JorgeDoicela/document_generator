# -*- coding: utf-8 -*-
"""Motor documental WordML / OpenXML (APA 7, temas configurables, OMML, tablas y bloques)."""
from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from . import (
        apa_docx,
        bloques,
        formato_institucional,
        markdown_docx,
        omml,
        openxml_utils,
        tablas_docx,
    )

__all__ = [
    "apa_docx",
    "bloques",
    "formato_institucional",
    "markdown_docx",
    "omml",
    "openxml_utils",
    "tablas_docx",
]

_SUBMODULOS = set(__all__)


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        return importlib.import_module(f".{nombre}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
