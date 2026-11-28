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
    from .auditoria import comprobar, esqueleto, ficha, rubrica, verificador_citas
    from .backends import backend_latex, backend_typst
    from .estilos import extractor_tema, preview_tema, temas
    from .graficos import visual
    from .nucleo import bibliografia, config, fuentes_comunes, ir_documento, motor_base, plataforma
    from .wordml import (
        apa_docx,
        bloques,
        formato_institucional,
        markdown_docx,
        omml,
        openxml_utils,
        tablas_docx,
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
    "comprobar",
    "config",
    "esqueleto",
    "extractor_tema",
    "ficha",
    "formato_institucional",
    "fuentes_comunes",
    "ir_documento",
    "markdown_docx",
    "motor_base",
    "omml",
    "openxml_utils",
    "plataforma",
    "preview_tema",
    "rubrica",
    "tablas_docx",
    "temas",
    "verificador_citas",
    "visual",
]

_SUBMODULOS_RUTAS: dict[str, str] = {
    "apa_docx": ".wordml.apa_docx",
    "backend_latex": ".backends.backend_latex",
    "backend_typst": ".backends.backend_typst",
    "bibliografia": ".nucleo.bibliografia",
    "bloques": ".wordml.bloques",
    "comprobar": ".auditoria.comprobar",
    "config": ".nucleo.config",
    "esqueleto": ".auditoria.esqueleto",
    "extractor_tema": ".estilos.extractor_tema",
    "ficha": ".auditoria.ficha",
    "formato_institucional": ".wordml.formato_institucional",
    "fuentes_comunes": ".nucleo.fuentes_comunes",
    "ir_documento": ".nucleo.ir_documento",
    "markdown_docx": ".wordml.markdown_docx",
    "motor_base": ".nucleo.motor_base",
    "omml": ".wordml.omml",
    "openxml_utils": ".wordml.openxml_utils",
    "plataforma": ".nucleo.plataforma",
    "preview_tema": ".estilos.preview_tema",
    "rubrica": ".auditoria.rubrica",
    "tablas_docx": ".wordml.tablas_docx",
    "temas": ".estilos.temas",
    "verificador_citas": ".auditoria.verificador_citas",
    "visual": ".graficos.visual",
}
_SUBMODULOS = set(__all__) - {"__version__"}


def __getattr__(nombre: str) -> Any:
    if nombre in _SUBMODULOS:
        ruta = _SUBMODULOS_RUTAS.get(nombre, f".{nombre}")
        modulo = importlib.import_module(ruta, __name__)
        globals()[nombre] = modulo
        return modulo
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")
