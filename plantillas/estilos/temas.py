# -*- coding: utf-8 -*-
"""Sistema extensible de temas documentales (presets oficiales `apa7` y `paper` + temas JSON).

Integra dos presets listos para usar:
  - `apa7`: Norma APA 7.a edición (portada universitaria, US Letter, Times New Roman 12 pt, doble espacio).
  - `paper`: Artículo científico / preprint moderno estilo arXiv/DeepMind (A4, Georgia 11 pt,
    cabecera directa en página 1 con resumen y línea divisoria, running header, tablas booktabs).

Además permite cargar cualquier tema institucional o personalizado vía `theme.json`
en `themes/` o `themes/local/` (o extraerlo desde un `.docx` existente).
"""
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from docx.shared import RGBColor

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from nucleo.config import RAIZ  # type: ignore[import-not-found]
else:
    from ..nucleo.config import RAIZ

DIR_TEMAS = RAIZ / "themes"
DIR_TEMAS_LOCALES = DIR_TEMAS / "local"

RGBTuple = Tuple[int, int, int]


@dataclass(frozen=True)
class TemaDocumental:
    """Definición completa de identidad tipográfica, márgenes y activos visuales."""

    nombre: str
    descripcion: str = ""
    fuente: str = "Arial"
    tamano_cuerpo: float = 11.0
    tamano_h1: float = 13.0
    tamano_h2: float = 11.5
    tamano_h3: float = 11.0
    interlineado: float = 1.15
    espacio_despues: float = 6.0
    sangria_primera_linea: bool = False
    sangria_pulgadas: float = 0.5
    alineacion_cuerpo: str = "justify"  # "justify" | "left" (APA 7 Sec. 2.23)
    h1_centrado: bool = False
    h1_color_primario: bool = True
    norma_apa7: bool = False
    margen_sup: float = 0.85
    margen_inf: float = 0.85
    margen_izq: float = 1.0
    margen_der: float = 1.0
    color_primario: RGBTuple = (30, 58, 138)
    color_texto: RGBTuple = (20, 20, 20)
    color_secundario: RGBTuple = (100, 110, 125)
    estilo_tabla: str = "grid"
    encabezado_texto: str = ""
    encabezado_subtitulo: str = ""
    estilo_encabezado: str = "default"  # "default" | "acento_derecho" | "linea_inferior"
    pie_texto: str = ""
    logo_portada: Optional[str] = None
    banner_inferior: Optional[str] = None
    imagen_encabezado: Optional[str] = None
    imagen_pie: Optional[str] = None
    mostrar_encabezado_en_portada: bool = False
    mostrar_pie_en_portada: bool = False
    distancia_encabezado: Optional[float] = None
    distancia_pie: Optional[float] = None
    directorio_base: Optional[str] = None
    ancho_pagina: float = 8.5
    alto_pagina: float = 11.0
    estilo_portada: str = "portada"  # "portada" (carátula aparte) | "articulo" (cabecera directa en pág. 1)
    alineacion_portada: str = "right"  # "right" | "center" | "left"

    def rgb_primario(self) -> RGBColor:
        return RGBColor(*self.color_primario)

    def rgb_texto(self) -> RGBColor:
        return RGBColor(*self.color_texto)

    def rgb_secundario(self) -> RGBColor:
        return RGBColor(*self.color_secundario)

    def resolver_activo(self, ruta_relativa: Optional[str]) -> Optional[Path]:
        """Resuelve una ruta de imagen relativa al directorio del tema o a la raíz del repo."""
        if not ruta_relativa:
            return None
        p = Path(ruta_relativa)
        if p.is_absolute():
            return p if p.exists() else None
        if self.directorio_base:
            cand = Path(self.directorio_base) / p
            if cand.exists():
                return cand
        cand_raiz = RAIZ / p
        return cand_raiz if cand_raiz.exists() else None


PRESETS: Dict[str, TemaDocumental] = {
    "apa7": TemaDocumental(
        nombre="apa7",
        descripcion="Norma APA 7.a edición (US Letter, Times New Roman 12 pt, doble espacio, márgenes 1\", tablas 3 líneas).",
        fuente="Times New Roman",
        tamano_cuerpo=12.0,
        tamano_h1=12.0,
        tamano_h2=12.0,
        tamano_h3=12.0,
        interlineado=2.0,
        espacio_despues=0.0,
        sangria_primera_linea=True,
        sangria_pulgadas=0.5,
        h1_centrado=True,
        h1_color_primario=True,
        norma_apa7=False,
        margen_sup=1.0,
        margen_inf=1.0,
        margen_izq=1.0,
        margen_der=1.0,
        color_primario=(0, 0, 0),
        color_texto=(0, 0, 0),
        color_secundario=(80, 80, 80),
        estilo_tabla="apa",
        ancho_pagina=8.5,
        alto_pagina=11.0,
        estilo_portada="portada",
    ),
    "paper": TemaDocumental(
        nombre="paper",
        descripcion="Artículo científico / preprint moderno (A4, Georgia 11 pt, cabecera directa en pág. 1, running header, tablas booktabs).",
        fuente="Georgia",
        tamano_cuerpo=11.0,
        tamano_h1=13.0,
        tamano_h2=11.0,
        tamano_h3=10.5,
        interlineado=1.24,
        espacio_despues=6.0,
        sangria_primera_linea=False,
        h1_centrado=False,
        margen_sup=0.95,
        margen_inf=0.85,
        margen_izq=0.87,
        margen_der=0.87,
        color_primario=(17, 24, 39),
        color_texto=(17, 24, 39),
        color_secundario=(107, 114, 128),
        estilo_tabla="apa",
        ancho_pagina=8.27,
        alto_pagina=11.69,
        estilo_portada="articulo",
    ),
}

_ALIAS_PRESETS: Dict[str, str] = {
    "arxiv": "paper",
    "preprint": "paper",
}


def _normalizar_rgb(valor: Union[List[int], Tuple[int, int, int], str]) -> RGBTuple:
    if isinstance(valor, str):
        hex_str = valor.lstrip("#").strip()
        if len(hex_str) == 6:
            return (int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16))
        raise ValueError(f"Color hex no válido: {valor!r}")
    if len(valor) != 3:
        raise ValueError(f"Color RGB debe tener 3 componentes: {valor!r}")
    componentes = (int(valor[0]), int(valor[1]), int(valor[2]))
    if any(c < 0 or c > 255 for c in componentes):
        raise ValueError(f"Componentes RGB fuera de rango (0-255): {valor!r}")
    return componentes


def _cargar_desde_json(ruta_json: Path) -> TemaDocumental:
    datos = json.loads(ruta_json.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        raise ValueError(f"El archivo de tema {ruta_json} debe contener un objeto JSON.")
    base_raw = str(datos.pop("hereda", "apa7")).strip().lower()
    base_nombre = _ALIAS_PRESETS.get(base_raw, base_raw)
    base = PRESETS.get(base_nombre, PRESETS["apa7"])
    campos = asdict(base)
    campos["directorio_base"] = str(ruta_json.parent.resolve())
    campos["nombre"] = ""

    desconocidas: List[str] = []
    for k, v in datos.items():
        if k not in campos:
            desconocidas.append(k)
            continue
        if k.startswith("color_"):
            campos[k] = _normalizar_rgb(v)
        else:
            campos[k] = v

    if desconocidas:
        print(
            f"[aviso] Tema {ruta_json.name}: claves desconocidas ignoradas: {', '.join(sorted(desconocidas))}",
            file=sys.stderr,
        )

    if not str(campos.get("nombre") or "").strip():
        campos["nombre"] = ruta_json.parent.name
    return TemaDocumental(**campos)


def cargar_tema(nombre_o_ruta: Union[str, Path, TemaDocumental] = "apa7") -> TemaDocumental:
    """Resuelve un tema desde el preset integrado (apa7), ruta JSON directa o carpetas themes/ y themes/local/."""
    if isinstance(nombre_o_ruta, TemaDocumental):
        return nombre_o_ruta

    clave = str(nombre_o_ruta).strip()
    clave_low = _ALIAS_PRESETS.get(clave.lower(), clave.lower())
    if clave_low in PRESETS:
        return PRESETS[clave_low]

    ruta = Path(clave)
    candidatos = [
        ruta,
        ruta / "theme.json" if ruta.is_dir() else ruta,
        DIR_TEMAS / clave / "theme.json",
        DIR_TEMAS_LOCALES / clave / "theme.json",
    ]
    for cand in candidatos:
        if cand.is_file() and cand.suffix.lower() == ".json":
            return _cargar_desde_json(cand)

    disponibles = ", ".join(listar_temas())
    raise ValueError(f"Tema documental no encontrado: {clave!r}. Disponibles: {disponibles}")


def listar_temas() -> List[str]:
    """Lista los presets integrados y los temas JSON detectados en themes/ y themes/local/."""
    encontrados = set(PRESETS.keys())
    for base in (DIR_TEMAS, DIR_TEMAS_LOCALES):
        if base.is_dir():
            for sub in base.iterdir():
                if sub.is_dir() and (sub / "theme.json").is_file():
                    encontrados.add(sub.name)
    return sorted(encontrados)


def _rgb_a_hex(rgb: RGBTuple) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def exportar_molde_tema(destino: Path, nombre: str, base: str = "apa7") -> Path:
    """Crea un archivo theme.json listo para personalizar por cualquier usuario u organización."""
    clave_base = _ALIAS_PRESETS.get(base.strip().lower(), base.strip().lower())
    preset = PRESETS.get(clave_base, PRESETS["apa7"])
    destino.mkdir(parents=True, exist_ok=True)
    archivo = destino / "theme.json"
    plantilla = {
        "nombre": nombre,
        "hereda": preset.nombre,
        "descripcion": f"Tema personalizado {nombre}",
        "fuente": preset.fuente,
        "tamano_cuerpo": preset.tamano_cuerpo,
        "interlineado": preset.interlineado,
        "ancho_pagina": preset.ancho_pagina,
        "alto_pagina": preset.alto_pagina,
        "estilo_portada": preset.estilo_portada,
        "color_primario": _rgb_a_hex(preset.color_primario),
        "color_texto": _rgb_a_hex(preset.color_texto),
        "color_secundario": _rgb_a_hex(preset.color_secundario),
        "estilo_tabla": preset.estilo_tabla,
        "estilo_encabezado": preset.estilo_encabezado,
        "encabezado_texto": preset.encabezado_texto,
        "encabezado_subtitulo": preset.encabezado_subtitulo,
        "pie_texto": preset.pie_texto,
        "logo_portada": preset.logo_portada,
        "banner_inferior": preset.banner_inferior,
        "imagen_encabezado": preset.imagen_encabezado,
        "imagen_pie": preset.imagen_pie,
        "mostrar_encabezado_en_portada": preset.mostrar_encabezado_en_portada,
        "mostrar_pie_en_portada": preset.mostrar_pie_en_portada,
    }
    archivo.write_text(json.dumps(plantilla, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return archivo
