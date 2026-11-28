# -*- coding: utf-8 -*-
"""Núcleo base agnóstico del motor: plataforma, configuración, protocolo de motores, bibliografía e IR."""
from __future__ import annotations

from . import bibliografia, config, fuentes_comunes, ir_documento, motor_base, plataforma

__all__ = [
    "bibliografia",
    "config",
    "fuentes_comunes",
    "ir_documento",
    "motor_base",
    "plataforma",
]
