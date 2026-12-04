# -*- coding: utf-8 -*-
"""Extractor automático de temas documentales desde archivos .docx o .pdf de referencia.

Inspecciona el OpenXML de documentos Word (.docx) o la geometría, tipografía,
trazos vectoriales e imágenes de documentos PDF (.pdf) para inferir tamaño de
página, márgenes, tipografía, interlineado, paleta cromática, estilo de tablas
e imágenes embebidas (membrete de encabezado, logo de portada y banner inferior),
generando un archivo `theme.json` reutilizable por `MotorInstitucional` y
`temas.cargar_tema()`.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Optional, Tuple

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import temas  # type: ignore[import-not-found]
else:
    from . import temas

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_W_BLIP = f"{{{_A_NS}}}blip"
_R_EMBED = f"{{{_R_NS}}}embed"

_EXTENSIONES_MIME = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/gif": ".gif",
    "image/bmp": ".bmp",
    "image/webp": ".webp",
}


@dataclass
class ResultadoExtraccion:
    """Resultado estructurado de la extracción de un tema desde un .docx."""

    ruta_json: Path
    tema: temas.TemaDocumental
    imagenes_extraidas: List[Path] = field(default_factory=list)
    detalles: List[str] = field(default_factory=list)


def _es_color_acento(hex_color: str) -> bool:
    """Devuelve True si el color hexadecimal no es negro puro, blanco puro ni gris neutro."""
    h = hex_color.lstrip("#").upper()
    if len(h) != 6 or not re.fullmatch(r"[0-9A-F]{6}", h):
        return False
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    # Descartar blancos, negros y grises muy neutros
    if max(r, g, b) < 35 or min(r, g, b) > 225:
        return False
    if max(r, g, b) - min(r, g, b) < 25:
        return False
    return True


def _es_gris_secundario(hex_color: str) -> bool:
    """Devuelve True si el color es un gris medio apto para texto secundario/subtítulos."""
    h = hex_color.lstrip("#").upper()
    if len(h) != 6 or not re.fullmatch(r"[0-9A-F]{6}", h):
        return False
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    mx, mn = max(r, g, b), min(r, g, b)
    return 65 <= mn and mx <= 150 and (mx - mn) <= 22


def _inferir_norma_apa7(
    *,
    ancho_pagina: float,
    alto_pagina: float,
    interlineado: float,
    sangria_primera_linea: bool,
    estilo_tabla: str,
    estilo_portada: str,
) -> bool:
    """Infiere si el documento extraído sigue el estándar APA 7.a edición en su cuerpo."""
    es_letter = abs(ancho_pagina - 8.5) <= 0.05 and abs(alto_pagina - 11.0) <= 0.05
    return (
        es_letter
        and estilo_portada == "portada"
        and interlineado >= 1.85
        and sangria_primera_linea
        and estilo_tabla == "apa"
    )


def _extraer_colores_estructurales_docx(doc: Any) -> Tuple[Optional[str], Optional[str]]:
    """Extrae color acento desde cabeceras de tabla (w:shd) y desde word/theme/theme1.xml (<a:accent1>)."""
    colores_tabla: Counter[str] = Counter()
    for tbl in doc.tables[:8]:
        if not tbl.rows:
            continue
        for celda in tbl.rows[0].cells[:6]:
            tc_pr = celda._tc.tcPr
            if tc_pr is None:
                continue
            shd = tc_pr.find(qn("w:shd"))
            if shd is None:
                continue
            fill = str(shd.get(qn("w:fill"), "")).strip().lstrip("#").upper()
            if len(fill) == 6 and _es_color_acento(f"#{fill}"):
                colores_tabla[f"#{fill}"] += 1
    color_tabla = colores_tabla.most_common(1)[0][0] if colores_tabla else None

    color_theme: Optional[str] = None
    try:
        from lxml import etree

        for rel in doc.part.rels.values():
            if "theme" in str(rel.reltype).lower():
                blob = getattr(rel.target_part, "blob", None)
                if not blob:
                    continue
                root = etree.fromstring(blob)
                accent1 = root.find(f".//{{{_A_NS}}}accent1/{{{_A_NS}}}srgbClr")
                if accent1 is not None:
                    val = str(accent1.get("val", "")).strip().upper()
                    if len(val) == 6 and _es_color_acento(f"#{val}"):
                        color_theme = f"#{val}"
                        break
    except Exception:
        pass
    return color_tabla, color_theme


def _color_hex_de_font(font: Any) -> Optional[str]:
    if font is None or font.color is None:
        return None
    rgb = font.color.rgb
    if rgb is None:
        return None
    return f"#{str(rgb).upper()}"


def _tamano_pt(val: Any) -> Optional[float]:
    if val is None:
        return None
    pt = getattr(val, "pt", None)
    if pt is None:
        return None
    return round(float(pt), 1)


def _normalizar_tamano_pagina(ancho_in: float, alto_in: float) -> Tuple[float, float]:
    """Ajusta tamaños de hoja estándar (A4, US Letter, Legal) si difieren <= 0.03 in por redondeo."""
    for std_w, std_h in ((8.27, 11.69), (8.5, 11.0), (8.5, 14.0)):
        if abs(ancho_in - std_w) <= 0.03 and abs(alto_in - std_h) <= 0.03:
            return std_w, std_h
    return round(ancho_in, 2), round(alto_in, 2)


def _percentil(valores: List[float], frac: float) -> float:
    """Devuelve el percentil `frac` (0..1) de una lista no vacía."""
    ordenados = sorted(valores)
    idx = int(round((len(ordenados) - 1) * max(0.0, min(1.0, frac))))
    return ordenados[idx]


def _margen_pulgadas(val: Any, defecto: float) -> float:
    if val is None:
        return defecto
    pulg = getattr(val, "inches", None)
    if pulg is None:
        return defecto
    valor = round(float(pulg), 2)
    return valor if 0.25 <= valor <= 2.5 else defecto


def _relacion_aspecto_imagen(datos: bytes) -> Optional[float]:
    """Devuelve ancho/alto usando Pillow para distinguir logos cuadrados de banners anchos."""
    try:
        import io

        from PIL import Image

        with Image.open(io.BytesIO(datos)) as img:
            w, h = img.size
            return (w / h) if h > 0 else None
    except Exception:
        return None


def _extraer_blips_de_elemento(el: Any, part: Any) -> List[Tuple[bytes, str]]:
    """Extrae pares (bytes_imagen, extension) de todos los nodos <a:blip> de un subárbol XML."""
    salida: List[Tuple[bytes, str]] = []
    vistos: set[str] = set()
    for blip in el.iter(_W_BLIP):
        rid = blip.get(_R_EMBED)
        if not rid or rid in vistos or rid not in part.rels:
            continue
        vistos.add(rid)
        rel = part.rels[rid]
        target = getattr(rel, "target_part", None)
        if target is None:
            continue
        blob = getattr(target, "blob", None)
        if not blob:
            continue
        ctype = str(getattr(target, "content_type", "")).lower()
        ext = _EXTENSIONES_MIME.get(ctype)
        if not ext:
            partname = str(getattr(target, "partname", ""))
            suf = Path(partname).suffix.lower()
            ext = suf if suf in (".png", ".jpg", ".jpeg", ".gif", ".bmp") else ".png"
        salida.append((blob, ext))
    return salida


def _detectar_estilo_tabla(doc: Any) -> str:
    """Detecta si las tablas del documento usan cuadrícula completa (grid) o solo horizontales (apa)."""
    for tabla in doc.tables:
        tbl_pr = tabla._tbl.tblPr
        if tbl_pr is not None:
            bordes = tbl_pr.find(qn("w:tblBorders"))
            if bordes is not None:
                for lado in ("left", "right", "insideV"):
                    el = bordes.find(qn(f"w:{lado}"))
                    if el is not None and el.get(qn("w:val"), "none") not in ("none", "nil"):
                        return "grid"
        for fila in tabla.rows[:2]:
            for celda in fila.cells[:3]:
                tc_pr = celda._tc.tcPr
                if tc_pr is None:
                    continue
                bordes = tc_pr.find(qn("w:tcBorders"))
                if bordes is None:
                    continue
                for lado in ("left", "right"):
                    el = bordes.find(qn(f"w:{lado}"))
                    if el is not None and el.get(qn("w:val"), "none") not in ("none", "nil"):
                        return "grid"
        return "apa"
    return "grid"


def _es_salto_pagina_xml(el: Any) -> bool:
    """Devuelve True si el elemento <w:p> contiene un salto de página explícito."""
    if any(br.get(qn("w:type")) == "page" for br in el.iter(qn("w:br"))):
        return True
    p_pr = el.find(qn("w:pPr"))
    return p_pr is not None and p_pr.find(qn("w:pageBreakBefore")) is not None


def extraer_tema_desde_docx(
    ruta_docx: Path | str,
    nombre: Optional[str] = None,
    *,
    destino: Optional[Path] = None,
    privado: bool = True,
) -> ResultadoExtraccion:
    """Analiza un archivo .docx y genera un tema reusable (`theme.json` + imágenes extraídas)."""
    archivo = Path(ruta_docx).resolve()
    if not archivo.is_file():
        raise FileNotFoundError(f"No existe el archivo .docx: {archivo}")

    slug_base = nombre or archivo.stem
    slug = re.sub(r"[^a-z0-9_-]+", "-", slug_base.strip().lower()).strip("-") or "tema-extraido"

    if destino is None:
        base_dir = temas.DIR_TEMAS_LOCALES if privado else temas.DIR_TEMAS
        carpeta_tema = base_dir / slug
    else:
        carpeta_tema = Path(destino)
    carpeta_tema.mkdir(parents=True, exist_ok=True)

    doc = Document(str(archivo))
    detalles: List[str] = []
    imagenes_extraidas: List[Path] = []

    # 1. Geometría de página y márgenes
    sec = doc.sections[0]
    ancho_pagina = round(float(sec.page_width.inches), 2) if sec.page_width else 8.5
    alto_pagina = round(float(sec.page_height.inches), 2) if sec.page_height else 11.0
    if not (5.0 <= ancho_pagina <= 17.0):
        ancho_pagina = 8.5
    if not (5.0 <= alto_pagina <= 22.0):
        alto_pagina = 11.0
    ancho_pagina, alto_pagina = _normalizar_tamano_pagina(ancho_pagina, alto_pagina)
    margen_sup = _margen_pulgadas(sec.top_margin, 0.85)
    margen_inf = _margen_pulgadas(sec.bottom_margin, 0.85)
    margen_izq = _margen_pulgadas(sec.left_margin, 1.0)
    margen_der = _margen_pulgadas(sec.right_margin, 1.0)
    detalles.append(
        f"Página: {ancho_pagina}\" × {alto_pagina}\" | "
        f"Márgenes: sup={margen_sup}\", inf={margen_inf}\", izq={margen_izq}\", der={margen_der}\""
    )

    # 2. Tipografía e interlineado (estilo Normal + muestreo de runs)
    fuente_normal = None
    tam_normal = None
    interlineado_normal: Optional[float] = None
    espacio_despues: Optional[float] = None
    try:
        normal = doc.styles["Normal"]
        fuente_normal = normal.font.name if normal.font and normal.font.name else None
        tam_normal = _tamano_pt(normal.font.size) if normal.font else None
        if normal.paragraph_format and isinstance(normal.paragraph_format.line_spacing, (int, float)):
            ls = float(normal.paragraph_format.line_spacing)
            if 0.9 <= ls <= 2.5:
                interlineado_normal = round(ls, 2)
        espacio_despues = _tamano_pt(normal.paragraph_format.space_after) if normal.paragraph_format else None
    except KeyError:
        pass
    if espacio_despues is None:
        espacio_despues = 6.0

    fuentes_runs: Counter[str] = Counter()
    tams_runs: Counter[float] = Counter()
    interlineados_p: Counter[float] = Counter()
    colores_acento: Counter[str] = Counter()
    colores_texto_oscuro: Counter[str] = Counter()
    colores_secundarios: Counter[str] = Counter()
    alineaciones_cuerpo: Counter[str] = Counter()
    h1_centrado = False
    sangria_primera_linea = False

    for p in doc.paragraphs[:120]:
        st_name = p.style.name if p.style else ""
        txt_p = p.text.strip()
        if st_name == "Heading 1" and p.alignment == WD_ALIGN_PARAGRAPH.CENTER:
            h1_centrado = True
        if p.paragraph_format and isinstance(p.paragraph_format.line_spacing, (int, float)):
            ls_p = float(p.paragraph_format.line_spacing)
            if 0.9 <= ls_p <= 2.5 and txt_p:
                interlineados_p[round(ls_p, 2)] += 1
        if st_name == "Normal" and len(txt_p) >= 60:
            if p.alignment == WD_ALIGN_PARAGRAPH.LEFT:
                alineaciones_cuerpo["left"] += 1
            elif p.alignment == WD_ALIGN_PARAGRAPH.JUSTIFY:
                alineaciones_cuerpo["justify"] += 1
        if (
            st_name == "Normal"
            and p.paragraph_format
            and p.paragraph_format.first_line_indent
            and getattr(p.paragraph_format.first_line_indent, "inches", 0) >= 0.35
        ):
            sangria_primera_linea = True

        for r in p.runs:
            txt = r.text.strip()
            if not txt:
                continue
            peso = min(len(txt), 80)
            if r.font.name:
                fuentes_runs[r.font.name] += peso
            tam_r = _tamano_pt(r.font.size)
            if tam_r and 8.5 <= tam_r <= 13.0:
                tams_runs[tam_r] += peso
            col_r = _color_hex_de_font(r.font)
            if col_r:
                if _es_color_acento(col_r):
                    boost = 5 if (st_name.startswith("Heading") or (tam_r and tam_r >= 13.0) or r.bold) else 1
                    colores_acento[col_r] += boost
                elif _es_gris_secundario(col_r):
                    colores_secundarios[col_r] += peso
                else:
                    h_c = col_r.lstrip("#")
                    if len(h_c) == 6 and max(int(h_c[0:2], 16), int(h_c[2:4], 16), int(h_c[4:6], 16)) <= 65:
                        colores_texto_oscuro[col_r] += peso

    fuente = fuentes_runs.most_common(1)[0][0] if fuentes_runs else (fuente_normal or "Arial")
    tam_cuerpo = tams_runs.most_common(1)[0][0] if tams_runs else (tam_normal or 11.0)
    interlineado = (
        interlineado_normal
        if interlineado_normal is not None
        else (interlineados_p.most_common(1)[0][0] if interlineados_p else 1.15)
    )
    alineacion_cuerpo = alineaciones_cuerpo.most_common(1)[0][0] if alineaciones_cuerpo else "justify"
    detalles.append(f"Tipografía cuerpo: {fuente} {tam_cuerpo} pt (interlineado {interlineado})")

    # 3. Color primario y tamaños de encabezados
    # Cascada: runs acento -> sombreado cabecera de tabla -> Heading 1 -> theme1.xml -> imágenes -> defecto
    color_tabla_docx, color_theme_docx = _extraer_colores_estructurales_docx(doc)
    color_primario_origen = "defecto"
    if colores_acento:
        color_primario = colores_acento.most_common(1)[0][0]
        color_primario_origen = "texto"
    elif color_tabla_docx:
        color_primario = color_tabla_docx
        color_primario_origen = "tabla"
    else:
        color_primario = "#1B365D"
    tam_h1, tam_h2, tam_h3 = max(tam_cuerpo + 2.0, 12.0), max(tam_cuerpo + 0.5, 11.0), tam_cuerpo
    try:
        h1 = doc.styles["Heading 1"]
        col_h1 = _color_hex_de_font(h1.font)
        if color_primario_origen == "defecto" and col_h1 and _es_color_acento(col_h1):
            color_primario = col_h1
            color_primario_origen = "Heading 1"
        tam_h1 = _tamano_pt(h1.font.size) or tam_h1
        if h1.paragraph_format and h1.paragraph_format.alignment == WD_ALIGN_PARAGRAPH.CENTER:
            h1_centrado = True
    except KeyError:
        pass
    if color_primario_origen == "defecto" and color_theme_docx:
        color_primario = color_theme_docx
        color_primario_origen = "tema Office"
    try:
        tam_h2 = _tamano_pt(doc.styles["Heading 2"].font.size) or tam_h2
    except KeyError:
        pass
    try:
        tam_h3 = _tamano_pt(doc.styles["Heading 3"].font.size) or tam_h3
    except KeyError:
        pass
    detalles.append(f"Color primario detectado: {color_primario}")

    # 4. Estilo de tablas
    estilo_tabla = _detectar_estilo_tabla(doc)
    detalles.append(f"Estilo de tabla inferido: {estilo_tabla}")

    # 5. Encabezado (imagen o texto)
    imagen_encabezado: Optional[str] = None
    encabezado_texto = ""
    for hdr in (sec.header, sec.first_page_header):
        if hdr is None:
            continue
        blips_hdr = _extraer_blips_de_elemento(hdr._element, hdr.part)
        if blips_hdr and not imagen_encabezado:
            blob, ext = blips_hdr[0]
            dest_img = carpeta_tema / f"header{ext}"
            dest_img.write_bytes(blob)
            imagen_encabezado = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(f"Imagen de encabezado extraída: {dest_img.name}")
            break
        if not encabezado_texto:
            txt_hdr = " ".join(p.text.strip() for p in hdr.paragraphs if p.text.strip()).strip()
            if txt_hdr:
                encabezado_texto = txt_hdr[:120]

    # 5b. Pie de página (imagen recurrente y/o texto descriptivo, excluyendo números de página)
    imagen_pie: Optional[str] = None
    mostrar_pie_en_portada = False
    pie_texto = ""
    for ftr in (sec.footer, sec.first_page_footer):
        if ftr is None:
            continue
        blips_ftr = _extraer_blips_de_elemento(ftr._element, ftr.part)
        if blips_ftr and not imagen_pie:
            blob_f, ext_f = blips_ftr[0]
            dest_f = carpeta_tema / f"footer{ext_f}"
            dest_f.write_bytes(blob_f)
            imagen_pie = dest_f.name
            imagenes_extraidas.append(dest_f)
            mostrar_pie_en_portada = True
            detalles.append(f"Imagen de pie de página extraída: {dest_f.name}")
        if not pie_texto:
            txt_ftr = " ".join(p.text.strip() for p in ftr.paragraphs if p.text.strip()).strip()
            txt_ftr = re.sub(r"\s*\|\s*$", "", txt_ftr).strip()
            if txt_ftr and not txt_ftr.isdigit():
                pie_texto = txt_ftr[:120]

    # 6. Imágenes de portada, alineación y detección de estilo de portada (portada aparte vs artículo directo)
    logo_portada: Optional[str] = None
    banner_inferior: Optional[str] = None
    imgs_portada: List[Tuple[bytes, str]] = []
    alins_portada: Counter[str] = Counter()
    bloques_portada = 0
    tiene_salto_portada = False
    heading_antes_salto = False
    for child in doc.element.body.iterchildren():
        if bloques_portada > 25:
            break
        if child.tag in (qn("w:p"), qn("w:tbl")):
            bloques_portada += 1
            imgs_portada.extend(_extraer_blips_de_elemento(child, doc.part))
            if child.tag == qn("w:p"):
                p_pr = child.find(qn("w:pPr"))
                p_st = p_pr.find(qn("w:pStyle")) if p_pr is not None else None
                st_val = (p_st.get(qn("w:val"), "") if p_st is not None else "").lower()
                if st_val.startswith(("heading", "titulo", "título")) and not tiene_salto_portada:
                    heading_antes_salto = True
                txt_child = "".join(child.itertext()).strip()
                if txt_child and p_pr is not None:
                    jc_el = p_pr.find(qn("w:jc"))
                    jc_val = (jc_el.get(qn("w:val"), "") if jc_el is not None else "").lower()
                    if jc_val in ("center", "right", "left"):
                        alins_portada[jc_val] += 1
                if _es_salto_pagina_xml(child):
                    tiene_salto_portada = True
                    break

    estilo_portada = "articulo" if (heading_antes_salto and not tiene_salto_portada) else "portada"
    alineacion_portada = alins_portada.most_common(1)[0][0] if alins_portada else "right"
    mostrar_encabezado_en_portada = bool(imagen_encabezado and not sec.different_first_page_header_footer)
    detalles.append(f"Estilo de portada inferido: {estilo_portada} (alineación: {alineacion_portada})")

    if len(imgs_portada) == 1:
        blob, ext = imgs_portada[0]
        ratio = _relacion_aspecto_imagen(blob)
        if ratio is not None and ratio >= 2.8:
            dest_img = carpeta_tema / f"banner_inferior{ext}"
            dest_img.write_bytes(blob)
            banner_inferior = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(f"Banner inferior extraído: {dest_img.name}")
        else:
            dest_img = carpeta_tema / f"logo_portada{ext}"
            dest_img.write_bytes(blob)
            logo_portada = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(f"Logo de portada extraído: {dest_img.name}")
    elif len(imgs_portada) >= 2:
        blob_top, ext_top = imgs_portada[0]
        dest_top = carpeta_tema / f"logo_portada{ext_top}"
        dest_top.write_bytes(blob_top)
        logo_portada = dest_top.name
        imagenes_extraidas.append(dest_top)
        detalles.append(f"Logo de portada extraído: {dest_top.name}")

        blob_bot, ext_bot = imgs_portada[-1]
        dest_bot = carpeta_tema / f"banner_inferior{ext_bot}"
        dest_bot.write_bytes(blob_bot)
        banner_inferior = dest_bot.name
        imagenes_extraidas.append(dest_bot)
        detalles.append(f"Banner inferior extraído: {dest_bot.name}")

    if color_primario_origen == "defecto" and imagenes_extraidas:
        col_img_docx = _color_dominante_acento_en_imagenes(imagenes_extraidas)
        if col_img_docx:
            color_primario = col_img_docx
            color_primario_origen = "identidad gráfica"

    color_texto_docx = colores_texto_oscuro.most_common(1)[0][0] if colores_texto_oscuro else "#141414"
    color_secundario_docx = colores_secundarios.most_common(1)[0][0] if colores_secundarios else "#69737D"
    norma_apa7_docx = _inferir_norma_apa7(
        ancho_pagina=ancho_pagina,
        alto_pagina=alto_pagina,
        interlineado=interlineado,
        sangria_primera_linea=sangria_primera_linea,
        estilo_tabla=estilo_tabla,
        estilo_portada=estilo_portada,
    )

    # 7. Escribir theme.json y cargar como TemaDocumental validado
    datos_json = {
        "nombre": slug,
        "hereda": "paper" if estilo_portada == "articulo" else "apa7",
        "descripcion": f"Tema extraído automáticamente desde {archivo.name}.",
        "fuente": fuente,
        "tamano_cuerpo": tam_cuerpo,
        "tamano_h1": tam_h1,
        "tamano_h2": tam_h2,
        "tamano_h3": tam_h3,
        "interlineado": interlineado,
        "espacio_despues": espacio_despues,
        "sangria_primera_linea": sangria_primera_linea,
        "alineacion_cuerpo": alineacion_cuerpo,
        "h1_centrado": h1_centrado,
        "norma_apa7": norma_apa7_docx,
        "margen_sup": margen_sup,
        "margen_inf": margen_inf,
        "margen_izq": margen_izq,
        "margen_der": margen_der,
        "ancho_pagina": ancho_pagina,
        "alto_pagina": alto_pagina,
        "estilo_portada": estilo_portada,
        "alineacion_portada": alineacion_portada,
        "color_primario": color_primario,
        "color_texto": color_texto_docx,
        "color_secundario": color_secundario_docx,
        "estilo_tabla": estilo_tabla,
        "encabezado_texto": encabezado_texto,
        "pie_texto": pie_texto,
        "logo_portada": logo_portada,
        "banner_inferior": banner_inferior,
        "imagen_encabezado": imagen_encabezado,
        "imagen_pie": imagen_pie,
        "mostrar_encabezado_en_portada": mostrar_encabezado_en_portada,
        "mostrar_pie_en_portada": mostrar_pie_en_portada,
    }
    ruta_json = carpeta_tema / "theme.json"
    ruta_json.write_text(json.dumps(datos_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tema_cargado = temas.cargar_tema(ruta_json)

    return ResultadoExtraccion(
        ruta_json=ruta_json,
        tema=tema_cargado,
        imagenes_extraidas=imagenes_extraidas,
        detalles=detalles,
    )


# ---------------------------------------------------------------------------
# Extracción desde PDF (PyMuPDF)
# ---------------------------------------------------------------------------

_MAPA_FUENTES_PDF: dict[str, str] = {
    "arial": "Arial",
    "arialmt": "Arial",
    "helvetica": "Arial",
    "helveticaneue": "Arial",
    "nimbus sans": "Arial",
    "nimbussans": "Arial",
    "liberationsans": "Arial",
    "timesnewroman": "Times New Roman",
    "timesnewromanps": "Times New Roman",
    "timesnewromanpsmt": "Times New Roman",
    "times": "Times New Roman",
    "timesroman": "Times New Roman",
    "liberationserif": "Times New Roman",
    "nimbusroman": "Times New Roman",
    "calibri": "Calibri",
    "cambria": "Cambria",
    "georgia": "Georgia",
    "garamond": "Garamond",
    "ebgaramond": "Garamond",
    "verdana": "Verdana",
    "tahoma": "Tahoma",
    "segoeui": "Segoe UI",
    "trebuchetms": "Trebuchet MS",
    "palatino": "Palatino Linotype",
    "palatinolinotype": "Palatino Linotype",
    "bookantiqua": "Book Antiqua",
    "courier": "Courier New",
    "couriernew": "Courier New",
    "couriernewps": "Courier New",
    "couriernewpsmt": "Courier New",
    "consolas": "Consolas",
    "dejavusans": "DejaVu Sans",
    "dejavuserif": "DejaVu Serif",
    "xcharter": "Georgia",
    "charter": "Georgia",
    "cmr": "Times New Roman",
    "cmbx": "Times New Roman",
    "cmti": "Times New Roman",
    "lmroman": "Times New Roman",
}

_SUFIJOS_FUENTE_RE = re.compile(
    r"(?:[-_,]?(?:bold|italic|oblique|regular|roman|medium|light|semibold|demibold|"
    r"extrabold|black|thin|condensed|narrow|book|mt|psmt|ps|std|pro|lt|ot))+",
    re.IGNORECASE,
)


def _normalizar_nombre_fuente_pdf(nombre_raw: str) -> str:
    """Normaliza nombres PostScript/subset de PDF (p. ej. 'ABCDEE+Arial-BoldMT' -> 'Arial')."""
    if not nombre_raw:
        return "Arial"
    limpio = re.sub(r"^[A-Z]{6}\+", "", nombre_raw.strip())
    base = limpio.split(",")[0].strip()
    clave_exacta = re.sub(r"[^a-z0-9]", "", base.lower())
    if clave_exacta in _MAPA_FUENTES_PDF:
        return _MAPA_FUENTES_PDF[clave_exacta]

    sin_sufijo = _SUFIJOS_FUENTE_RE.sub("", base).strip(" -_")
    clave_limpia = re.sub(r"[^a-z0-9]", "", sin_sufijo.lower())
    # Quitar dígitos finales de fuentes TeX como CMR10 / LMRoman10
    clave_sin_dig = re.sub(r"\d+$", "", clave_limpia)
    if clave_limpia in _MAPA_FUENTES_PDF:
        return _MAPA_FUENTES_PDF[clave_limpia]
    if clave_sin_dig in _MAPA_FUENTES_PDF:
        return _MAPA_FUENTES_PDF[clave_sin_dig]

    if sin_sufijo:
        # Separar CamelCase razonable (ej. 'OpenSans' -> 'Open Sans')
        espaciado = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", sin_sufijo).strip()
        return espaciado or "Arial"
    return "Arial"


def _muestrear_color_acento_imagen(ruta: Path) -> Optional[Tuple[str, int]]:
    """Devuelve (hex_color, pixeles_acento) del tono saturado dominante en una imagen."""
    try:
        from PIL import Image
    except Exception:
        return None
    if not ruta.is_file():
        return None

    buckets: Counter[Tuple[int, int, int]] = Counter()
    sumas: dict[Tuple[int, int, int], List[int]] = {}
    try:
        with Image.open(ruta) as img:
            rgba = img.convert("RGBA")
            rgba.thumbnail((200, 200))
            raw = rgba.tobytes()
            for i in range(0, len(raw), 4):
                r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
                if a < 180:
                    continue
                mx, mn = max(r, g, b), min(r, g, b)
                if mx < 45 or mn > 215 or (mx - mn) < 40:
                    continue
                bucket = (r // 16, g // 16, b // 16)
                buckets[bucket] += 1
                acc = sumas.setdefault(bucket, [0, 0, 0])
                acc[0] += r
                acc[1] += g
                acc[2] += b
    except Exception:
        return None

    if not buckets:
        return None
    top_bucket, count = buckets.most_common(1)[0]
    if count < 12:
        return None
    sr, sg, sb = sumas[top_bucket]
    return f"#{sr // count:02X}{sg // count:02X}{sb // count:02X}", count


def _color_dominante_acento_en_imagenes(rutas_imagenes: List[Path]) -> Optional[str]:
    """Muestrea píxeles saturados de activos gráficos extraídos priorizando logos/banners de marca."""
    prioritarias: List[Path] = []
    secundarias: List[Path] = []
    for ruta in rutas_imagenes:
        stem = ruta.stem.lower()
        if any(k in stem for k in ("logo", "footer", "banner")):
            prioritarias.append(ruta)
        else:
            secundarias.append(ruta)

    for grupo in (prioritarias, secundarias):
        mejor_hex: Optional[str] = None
        mejor_cnt = 0
        for ruta in grupo:
            res = _muestrear_color_acento_imagen(ruta)
            if res and res[1] > mejor_cnt:
                mejor_hex, mejor_cnt = res
        if mejor_hex:
            return mejor_hex
    return None


def _redondear_medio_pt(valor: float) -> float:
    return round(valor * 2.0) / 2.0


def _detectar_estilo_tabla_pdf(paginas_muestra: List[Any], estilo_portada: str) -> str:
    """Infiere 'grid' vs 'apa' inspeccionando las líneas vectoriales dentro de tablas detectadas."""
    tablas_encontradas = 0
    con_verticales = 0
    for page in paginas_muestra:
        try:
            finder = page.find_tables()
            tablas = list(finder.tables) if finder else []
        except Exception:
            tablas = []
        if not tablas:
            continue
        drawings = page.get_drawings()
        for tbl in tablas:
            tablas_encontradas += 1
            tx0, ty0, tx1, ty1 = tbl.bbox
            v_lines = 0
            for d in drawings:
                rect = d.get("rect")
                if rect is None:
                    continue
                if rect.x1 < tx0 - 4 or rect.x0 > tx1 + 4 or rect.y1 < ty0 - 4 or rect.y0 > ty1 + 4:
                    continue
                for item in d.get("items", ()):
                    op = item[0]
                    if op == "l":
                        p1, p2 = item[1], item[2]
                        if abs(p1.x - p2.x) <= 1.5 and abs(p1.y - p2.y) >= 12.0:
                            v_lines += 1
                    elif op == "re":
                        r = item[1]
                        if r.height >= 12.0 and r.width >= 12.0 and d.get("color") is not None:
                            v_lines += 2
                        elif r.width <= 2.5 and r.height >= 12.0:
                            v_lines += 1
            if v_lines >= 2:
                con_verticales += 1

    if tablas_encontradas > 0:
        return "grid" if con_verticales > 0 else "apa"
    return "apa" if estilo_portada == "articulo" else "grid"


_COLORES_HIPERVINCULO = {"#0000FF", "#0000EE", "#0563C1", "#1155CC"}


def _es_color_hipervinculo(hex_color: str) -> bool:
    return hex_color.upper() in _COLORES_HIPERVINCULO


def _es_texto_numero_pagina(texto: str) -> bool:
    limpio = texto.strip()
    if not limpio:
        return True
    if limpio.isdigit():
        return True
    return bool(re.fullmatch(r"(?:p[aá]g(?:ina)?\.?\s*)?\d+(?:\s*(?:de|/)\s*\d+)?", limpio, re.IGNORECASE))


def _detectar_vectores_recurrentes_hf(
    paginas_muestra: List[Any],
    indices_muestra: List[int],
    min_reps: int,
    w_pt: float,
    h_pt: float,
) -> dict[str, Any]:
    """Detecta elementos vectoriales recurrentes en encabezado y pie de página (sin imágenes raster).

    Identifica:
      - `estilo_encabezado`: "acento_derecho" (franja vertical coloreada a la derecha) o
        "linea_inferior" (filete horizontal a todo lo ancho).
      - `hdr_clip_rect`: bbox de membrete vectorial complejo para renderizar a 300 DPI.
      - `ftr_clip_rect`: bbox de banda/pie vectorial complejo para renderizar a 300 DPI.
      - `hdr_en_p0` / `ftr_en_p0`: si el elemento vectorial aparece también en la portada.
    """
    hdr_buckets: dict[Tuple[int, int, int, int], List[Tuple[int, Any, bool]]] = {}
    ftr_buckets: dict[Tuple[int, int, int, int], List[Tuple[int, Any, bool]]] = {}

    for idx_lista, page in enumerate(paginas_muestra):
        idx_pag = indices_muestra[idx_lista]
        for d in page.get_drawings():
            rect = d.get("rect")
            if rect is None:
                continue
            rw, rh = float(rect.width), float(rect.height)
            if rw < 2.0 and rh < 2.0:
                continue
            # Ignorar fondos de página completa
            if rw > w_pt * 0.96 and rh > h_pt * 0.85:
                continue
            tiene_color = False
            for kcol in ("fill", "color"):
                c = d.get(kcol)
                if c and len(c) == 3:
                    hx = "#{:02X}{:02X}{:02X}".format(
                        int(round(c[0] * 255)), int(round(c[1] * 255)), int(round(c[2] * 255))
                    )
                    if _es_color_acento(hx):
                        tiene_color = True
                        break
            # Cuantizar bbox a 4 pt para agrupar dibujos recurrentes entre páginas
            clave = (
                int(round(rect.x0 / 4.0)),
                int(round(rect.y0 / 4.0)),
                int(round(rect.x1 / 4.0)),
                int(round(rect.y1 / 4.0)),
            )
            if rect.y1 <= h_pt * 0.14:
                hdr_buckets.setdefault(clave, []).append((idx_pag, rect, tiene_color))
            elif rect.y0 >= h_pt * 0.86:
                ftr_buckets.setdefault(clave, []).append((idx_pag, rect, tiene_color))

    estilo_encabezado = "default"
    hdr_rects_rec: List[Any] = []
    hdr_en_p0 = False
    for occs in hdr_buckets.values():
        pags = {p for p, _, _ in occs}
        if len(pags) < min_reps:
            continue
        r = occs[0][1]
        coloreado = any(c for _, _, c in occs)
        if 0 in pags:
            hdr_en_p0 = True
        # Franja vertical coloreada en esquina superior derecha -> acento_derecho
        if coloreado and 4.0 <= r.width <= 26.0 and r.height >= 24.0 and r.x0 >= w_pt * 0.78:
            estilo_encabezado = "acento_derecho"
        # Línea horizontal fina en encabezado -> linea_inferior
        elif r.width >= w_pt * 0.50 and r.height <= 4.5 and estilo_encabezado == "default":
            estilo_encabezado = "linea_inferior"
        elif coloreado and r.width >= 36.0 and r.height >= 12.0:
            hdr_rects_rec.append(r)

    ftr_rects_rec: List[Any] = []
    ftr_en_p0 = False
    for occs in ftr_buckets.values():
        pags = {p for p, _, _ in occs}
        if len(pags) < min_reps:
            continue
        r = occs[0][1]
        coloreado = any(c for _, _, c in occs)
        if coloreado and r.width >= 100.0 and r.height >= 12.0:
            ftr_rects_rec.append(r)
            if 0 in pags:
                ftr_en_p0 = True

    def _unir(rects: List[Any]) -> Optional[Tuple[float, float, float, float]]:
        if not rects:
            return None
        return (
            min(float(r.x0) for r in rects),
            min(float(r.y0) for r in rects),
            max(float(r.x1) for r in rects),
            max(float(r.y1) for r in rects),
        )

    return {
        "estilo_encabezado": estilo_encabezado,
        "hdr_clip": _unir(hdr_rects_rec),
        "ftr_clip": _unir(ftr_rects_rec),
        "hdr_en_p0": hdr_en_p0,
        "ftr_en_p0": ftr_en_p0,
    }


def extraer_tema_desde_pdf(
    ruta_pdf: Path | str,
    nombre: Optional[str] = None,
    *,
    destino: Optional[Path] = None,
    privado: bool = True,
) -> ResultadoExtraccion:
    """Analiza un archivo .pdf con PyMuPDF y genera un tema reusable (`theme.json` + imágenes)."""
    archivo = Path(ruta_pdf).resolve()
    if not archivo.is_file():
        raise FileNotFoundError(f"No existe el archivo .pdf: {archivo}")

    try:
        import pymupdf  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Para extraer temas desde PDF se requiere PyMuPDF. Instálalo con: pip install pymupdf"
        ) from exc

    # Limpiar doble extensión común como "archivo.docx.pdf"
    stem_limpio = archivo.stem
    if stem_limpio.lower().endswith(".docx"):
        stem_limpio = stem_limpio[:-5]
    slug_base = nombre or stem_limpio
    slug = re.sub(r"[^a-z0-9_-]+", "-", slug_base.strip().lower()).strip("-") or "tema-extraido"

    if destino is None:
        base_dir = temas.DIR_TEMAS_LOCALES if privado else temas.DIR_TEMAS
        carpeta_tema = base_dir / slug
    else:
        carpeta_tema = Path(destino)
    carpeta_tema.mkdir(parents=True, exist_ok=True)

    detalles: List[str] = []
    imagenes_extraidas: List[Path] = []

    with pymupdf.open(str(archivo)) as doc:
        if len(doc) == 0:
            raise ValueError(f"El archivo PDF no contiene páginas: {archivo}")

        p0 = doc[0]
        w_pt, h_pt = float(p0.rect.width), float(p0.rect.height)
        ancho_pagina = round(w_pt / 72.0, 2)
        alto_pagina = round(h_pt / 72.0, 2)
        if not (5.0 <= ancho_pagina <= 17.0):
            ancho_pagina = 8.5
        if not (5.0 <= alto_pagina <= 22.0):
            alto_pagina = 11.0
        ancho_pagina, alto_pagina = _normalizar_tamano_pagina(ancho_pagina, alto_pagina)

        # Muestrear hasta 10 páginas representativas (siempre incluye pág. 1 e interiores)
        num_pags = len(doc)
        if num_pags <= 10:
            indices_muestra = list(range(num_pags))
        else:
            paso = max(1, (num_pags - 1) // 9)
            indices_muestra = [0] + list(range(1, num_pags, paso))[:9]
        paginas_muestra = [doc[i] for i in indices_muestra]

        # 1. Análisis de tipografía, colores, márgenes e interlineado
        fuentes_cuerpo: Counter[str] = Counter()
        tams_cuerpo: Counter[float] = Counter()
        colores_acento_texto: Counter[str] = Counter()
        colores_acento_vector: Counter[str] = Counter()
        colores_texto_oscuro: Counter[str] = Counter()
        colores_secundarios: Counter[str] = Counter()
        tams_headings: List[float] = []
        headings_centrados = 0
        headings_totales = 0
        parrafos_multilinea_cuerpo = 0
        parrafos_con_sangria = 0
        parrafos_justificados = 0
        parrafos_izquierda = 0
        alins_portada_pdf: Counter[str] = Counter()
        ratios_interlineado: List[float] = []

        xs0_cuerpo: List[float] = []
        xs1_cuerpo: List[float] = []
        ys0_cuerpo: List[float] = []
        ys1_cuerpo: List[float] = []
        headers_txt: Counter[str] = Counter()
        footers_txt: Counter[str] = Counter()

        chars_cuerpo_p1 = 0
        bloques_largos_p1 = 0

        for idx_lista, page in enumerate(paginas_muestra):
            idx_pag = indices_muestra[idx_lista]
            pw, ph = float(page.rect.width), float(page.rect.height)
            es_interior = idx_pag > 0 or num_pags == 1

            # Trazos/rellenos vectoriales para color acento
            for d in page.get_drawings():
                for clave_col in ("fill", "color"):
                    col_vec = d.get(clave_col)
                    if col_vec and len(col_vec) == 3:
                        hx = "#{:02X}{:02X}{:02X}".format(
                            int(round(col_vec[0] * 255)),
                            int(round(col_vec[1] * 255)),
                            int(round(col_vec[2] * 255)),
                        )
                        if _es_color_acento(hx):
                            colores_acento_vector[hx] += 1

            info_txt = page.get_text("dict")
            for bloque in info_txt.get("blocks", []):
                if bloque.get("type") != 0:
                    continue
                lineas = bloque.get("lines", [])
                if not lineas:
                    continue
                bx0, by0, bx1, by1 = bloque["bbox"]
                texto_bloque = " ".join(
                    s.get("text", "").strip()
                    for ln in lineas
                    for s in ln.get("spans", [])
                    if s.get("text", "").strip()
                ).strip()
                if not texto_bloque:
                    continue

                # Detectar texto en zonas de encabezado y pie de página
                if by1 < ph * 0.085:
                    if es_interior and not _es_texto_numero_pagina(texto_bloque):
                        headers_txt[texto_bloque[:120]] += 1
                    continue
                if by0 > ph * 0.915:
                    if es_interior and not _es_texto_numero_pagina(texto_bloque):
                        footers_txt[texto_bloque[:120]] += 1
                    continue

                # Contar densidad de cuerpo y alineación en pág. 1 para inferir portada vs artículo
                if idx_pag == 0:
                    tam_max_b = max(
                        (float(s.get("size", 0.0)) for ln in lineas for s in ln.get("spans", [])),
                        default=0.0,
                    )
                    if 8.0 <= tam_max_b <= 13.0 and len(texto_bloque) >= 40:
                        chars_cuerpo_p1 += len(texto_bloque)
                        if len(texto_bloque) >= 120:
                            bloques_largos_p1 += 1
                    # Inferir alineación de portada según posición horizontal de bloques significativos
                    if len(texto_bloque) >= 4 and (bx1 - bx0) < pw * 0.78:
                        margen_i = bx0
                        margen_d = pw - bx1
                        if abs(margen_i - margen_d) <= 28.0:
                            alins_portada_pdf["center"] += 1
                        elif margen_d + 24.0 < margen_i:
                            alins_portada_pdf["right"] += 1
                        else:
                            alins_portada_pdf["left"] += 1

                # Recopilar márgenes en páginas interiores
                if es_interior and len(texto_bloque) >= 20:
                    xs0_cuerpo.append(bx0)
                    xs1_cuerpo.append(bx1)
                    ys0_cuerpo.append(by0)
                    ys1_cuerpo.append(by1)

                # Detectar sangría de primera línea y alineación (justify vs left) en párrafos de cuerpo
                if es_interior and len(lineas) >= 3 and (bx1 - bx0) >= pw * 0.55:
                    if not re.match(r"^(?:\d+[\.\)]\s*|[•\-–—\*]\s+)", texto_bloque):
                        x_primera = lineas[0]["bbox"][0]
                        x_resto = [ln["bbox"][0] for ln in lineas[1:]]
                        x_base = min(x_resto)
                        if (max(x_resto) - x_base) <= 4.0:
                            parrafos_multilinea_cuerpo += 1
                            if 18.0 <= (x_primera - x_base) <= 50.0:
                                parrafos_con_sangria += 1
                            # Líneas no finales: si terminan alineadas a la derecha -> justify; si no -> left
                            x1_no_final = [ln["bbox"][2] for ln in lineas[:-1]]
                            if len(x1_no_final) >= 2:
                                rango_der = max(x1_no_final) - min(x1_no_final)
                                if rango_der <= 4.5:
                                    parrafos_justificados += 1
                                elif rango_der >= 10.0:
                                    parrafos_izquierda += 1

                # Muestrear spans para tipografía, colores y encabezados
                prev_y0: Optional[float] = None
                prev_size: Optional[float] = None
                for ln in lineas:
                    spans = [s for s in ln.get("spans", []) if s.get("text", "").strip()]
                    if not spans:
                        continue
                    ln_y0 = float(ln["bbox"][1])
                    ln_sizes = [float(s.get("size", 11.0)) for s in spans]
                    ln_size_dom = _redondear_medio_pt(max(set(ln_sizes), key=ln_sizes.count))
                    if (
                        es_interior
                        and prev_y0 is not None
                        and prev_size is not None
                        and abs(ln_size_dom - prev_size) <= 0.5
                        and 8.5 <= ln_size_dom <= 13.5
                    ):
                        dy = ln_y0 - prev_y0
                        if ln_size_dom * 1.0 <= dy <= ln_size_dom * 2.8:
                            # Factor de interlineado Word: 1.0x ~= 1.10 * font_size
                            ratios_interlineado.append(dy / (ln_size_dom * 1.10))
                    prev_y0 = ln_y0
                    prev_size = ln_size_dom

                    for s in spans:
                        txt = s.get("text", "").strip()
                        if not txt:
                            continue
                        peso = min(len(txt), 80)
                        tam = _redondear_medio_pt(float(s.get("size", 11.0)))
                        f_norm = _normalizar_nombre_fuente_pdf(str(s.get("font", "")))
                        flags = int(s.get("flags", 0))
                        es_bold = bool(flags & 16) or ("bold" in str(s.get("font", "")).lower())
                        col_int = int(s.get("color", 0))
                        col_hex = f"#{col_int:06X}"

                        if 8.0 <= tam <= 13.5:
                            fuentes_cuerpo[f_norm] += peso
                            tams_cuerpo[tam] += peso
                        elif not fuentes_cuerpo:
                            fuentes_cuerpo[f_norm] += peso

                        if _es_color_acento(col_hex):
                            es_titulo_span = es_bold or tam >= 13.0
                            es_enlace_txt = txt.lower().startswith(("http://", "https://", "www.")) or "@" in txt
                            # Ignorar colores estándar de hipervínculo salvo que sea un título real
                            if not (es_enlace_txt or (_es_color_hipervinculo(col_hex) and not es_titulo_span)):
                                boost = 5 if (es_titulo_span or idx_pag == 0) else 1
                                colores_acento_texto[col_hex] += boost
                        else:
                            r_c, g_c, b_c = (col_int >> 16) & 255, (col_int >> 8) & 255, col_int & 255
                            if max(r_c, g_c, b_c) <= 85:
                                colores_texto_oscuro[col_hex] += peso
                            elif _es_gris_secundario(col_hex):
                                colores_secundarios[col_hex] += peso

                    # Detección de encabezados (líneas cortas con tamaño mayor o negrita destacada)
                    if es_interior and len(lineas) <= 2 and len(texto_bloque) <= 100:
                        if ln_size_dom >= 12.0 and any(
                            bool(int(s.get("flags", 0)) & 16) or ("bold" in str(s.get("font", "")).lower())
                            for s in spans
                        ):
                            tams_headings.append(ln_size_dom)
                            headings_totales += 1
                            cx = (ln["bbox"][0] + ln["bbox"][2]) / 2.0
                            if abs(cx - pw / 2.0) <= 24.0:
                                headings_centrados += 1

        sangria_detectada = (
            parrafos_con_sangria >= 2
            and parrafos_multilinea_cuerpo > 0
            and (parrafos_con_sangria / parrafos_multilinea_cuerpo) >= 0.4
        )

        # Consolidar márgenes (percentiles para filtrar tablas o elementos flotantes fuera de caja)
        if xs0_cuerpo and xs1_cuerpo and ys0_cuerpo and ys1_cuerpo:
            x0_ref = _percentil(xs0_cuerpo, 0.10) if len(xs0_cuerpo) >= 5 else min(xs0_cuerpo)
            x1_ref = _percentil(xs1_cuerpo, 0.90) if len(xs1_cuerpo) >= 5 else max(xs1_cuerpo)
            y0_ref = _percentil(ys0_cuerpo, 0.05) if len(ys0_cuerpo) >= 5 else min(ys0_cuerpo)
            y1_ref = _percentil(ys1_cuerpo, 0.95) if len(ys1_cuerpo) >= 5 else max(ys1_cuerpo)
            margen_izq = round(max(0.4, min(2.0, x0_ref / 72.0)), 2)
            margen_der = round(max(0.4, min(2.0, (w_pt - x1_ref) / 72.0)), 2)
            margen_sup = round(max(0.4, min(2.0, y0_ref / 72.0)), 2)
            margen_inf = round(max(0.4, min(2.0, (h_pt - y1_ref) / 72.0)), 2)
        else:
            margen_sup, margen_inf, margen_izq, margen_der = 0.85, 0.85, 1.0, 1.0

        detalles.append(
            f"Página: {ancho_pagina}\" × {alto_pagina}\" | "
            f"Márgenes: sup={margen_sup}\", inf={margen_inf}\", izq={margen_izq}\", der={margen_der}\""
        )

        # Consolidar tipografía e interlineado
        fuente = fuentes_cuerpo.most_common(1)[0][0] if fuentes_cuerpo else "Arial"
        tam_cuerpo = tams_cuerpo.most_common(1)[0][0] if tams_cuerpo else 11.0
        if ratios_interlineado:
            ratios_ord = sorted(ratios_interlineado)
            mediana_ls = ratios_ord[len(ratios_ord) // 2]
            interlineado = round(max(1.0, min(2.2, mediana_ls)), 2)
        else:
            interlineado = 1.15
        espacio_despues = 0.0 if interlineado >= 1.85 else 6.0
        detalles.append(f"Tipografía cuerpo: {fuente} {tam_cuerpo} pt (interlineado {interlineado})")

        # Tamaños de encabezados
        tams_h_distintos = sorted({t for t in tams_headings if t > tam_cuerpo}, reverse=True)
        tam_h1 = tams_h_distintos[0] if len(tams_h_distintos) >= 1 else max(tam_cuerpo + 2.0, 12.0)
        tam_h2 = tams_h_distintos[1] if len(tams_h_distintos) >= 2 else max(tam_cuerpo + 0.5, 11.0)
        tam_h3 = tams_h_distintos[2] if len(tams_h_distintos) >= 3 else tam_cuerpo
        h1_centrado = headings_totales > 0 and (headings_centrados / headings_totales) >= 0.6

        # 2. Inferir estilo de portada (portada aparte vs artículo directo en pág. 1)
        if num_pags == 1:
            estilo_portada = "articulo" if chars_cuerpo_p1 >= 400 else "portada"
        else:
            estilo_portada = "articulo" if (chars_cuerpo_p1 >= 550 and bloques_largos_p1 >= 2) else "portada"
        detalles.append(f"Estilo de portada inferido: {estilo_portada}")

        # 3. Estilo de tablas
        estilo_tabla = _detectar_estilo_tabla_pdf(paginas_muestra, estilo_portada)
        detalles.append(f"Estilo de tabla inferido: {estilo_tabla}")

        # 4. Extracción inteligente de imágenes por recurrencia y zona
        # Agrupar instancias por xref: {xref: [(idx_pag, rect, ext, width, height)]}
        instancias_img: dict[int, List[Tuple[int, Any]]] = {}
        meta_img: dict[int, dict[str, Any]] = {}
        for idx_lista, page in enumerate(paginas_muestra):
            idx_pag = indices_muestra[idx_lista]
            for img_info in page.get_images(full=True):
                xref = int(img_info[0])
                rects = page.get_image_rects(xref)
                if not rects:
                    continue
                if xref not in meta_img:
                    try:
                        extr = doc.extract_image(xref)
                    except Exception:
                        continue
                    if not extr or extr.get("width", 0) < 8 or extr.get("height", 0) < 8:
                        continue
                    meta_img[xref] = extr
                for r in rects:
                    if r.width < 5.0 or r.height < 5.0:
                        continue
                    instancias_img.setdefault(xref, []).append((idx_pag, r))

        min_reps = 2 if len(paginas_muestra) >= 2 else 1
        header_rects: List[Tuple[int, Any]] = []
        footer_rects: List[Tuple[int, Any]] = []
        portada_imgs: List[Tuple[int, Any]] = []

        for xref, occs in instancias_img.items():
            pags_unicas = {p_idx for p_idx, _ in occs}
            rect_rep = occs[0][1]
            yc = (rect_rep.y0 + rect_rep.y1) / 2.0
            es_recurrente = len(pags_unicas) >= min_reps

            if es_recurrente and yc < h_pt * 0.15:
                header_rects.append((xref, rect_rep))
            elif (es_recurrente or (0 in pags_unicas and estilo_portada == "portada")) and yc > h_pt * 0.85:
                if rect_rep.width >= 72.0:
                    footer_rects.append((xref, rect_rep))
            elif 0 in pags_unicas and len(pags_unicas) == 1 and estilo_portada == "portada":
                portada_imgs.append((xref, rect_rep))

        imagen_encabezado: Optional[str] = None
        imagen_pie: Optional[str] = None
        banner_inferior: Optional[str] = None
        logo_portada: Optional[str] = None
        mostrar_encabezado_en_portada = any(
            0 in {p_idx for p_idx, _ in instancias_img.get(xref_h, [])}
            for xref_h, _ in header_rects
        )
        footer_es_recurrente = any(
            len({p_idx for p_idx, _ in instancias_img.get(xref_f, [])}) >= min_reps
            for xref_f, _ in footer_rects
        )
        mostrar_pie_en_portada = footer_es_recurrente and any(
            0 in {p_idx for p_idx, _ in instancias_img.get(xref_f, [])}
            for xref_f, _ in footer_rects
        )

        # 4a. Encabezado visual (imagen única o clúster compuesto renderizado a 300 DPI)
        if len(header_rects) == 1:
            xref_h, _ = header_rects[0]
            extr = meta_img[xref_h]
            ext = "." + str(extr.get("ext", "png")).lower().replace("jpeg", "jpg")
            dest_img = carpeta_tema / f"header{ext}"
            dest_img.write_bytes(extr["image"])
            imagen_encabezado = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(f"Imagen de encabezado extraída: {dest_img.name}")
        elif len(header_rects) >= 2:
            ux0 = min(r.x0 for _, r in header_rects)
            uy0 = min(r.y0 for _, r in header_rects)
            ux1 = max(r.x1 for _, r in header_rects)
            uy1 = max(r.y1 for _, r in header_rects)
            clip = pymupdf.Rect(max(0.0, ux0 - 2.0), max(0.0, uy0 - 2.0), min(w_pt, ux1 + 2.0), min(h_pt, uy1 + 2.0))
            pix = p0.get_pixmap(clip=clip, dpi=300)
            dest_img = carpeta_tema / "header.png"
            pix.save(str(dest_img))
            imagen_encabezado = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(
                f"Imagen de encabezado compuesta extraída ({len(header_rects)} elementos): {dest_img.name}"
            )

        # 4b. Banner inferior / pie gráfico recurrente
        if len(footer_rects) == 1:
            xref_f, _ = footer_rects[0]
            extr = meta_img[xref_f]
            ext = "." + str(extr.get("ext", "png")).lower().replace("jpeg", "jpg")
            nombre_pie = f"footer{ext}" if footer_es_recurrente else f"banner_inferior{ext}"
            dest_img = carpeta_tema / nombre_pie
            dest_img.write_bytes(extr["image"])
            banner_inferior = dest_img.name
            if footer_es_recurrente:
                imagen_pie = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(
                f"Pie de página gráfico recurrente extraído: {dest_img.name}"
                if footer_es_recurrente
                else f"Banner inferior extraído: {dest_img.name}"
            )
        elif len(footer_rects) >= 2:
            ux0 = min(r.x0 for _, r in footer_rects)
            uy0 = min(r.y0 for _, r in footer_rects)
            ux1 = max(r.x1 for _, r in footer_rects)
            uy1 = max(r.y1 for _, r in footer_rects)
            clip = pymupdf.Rect(max(0.0, ux0 - 2.0), max(0.0, uy0 - 2.0), min(w_pt, ux1 + 2.0), min(h_pt, uy1 + 2.0))
            pix = p0.get_pixmap(clip=clip, dpi=300)
            nombre_pie = "footer.png" if footer_es_recurrente else "banner_inferior.png"
            dest_img = carpeta_tema / nombre_pie
            pix.save(str(dest_img))
            banner_inferior = dest_img.name
            if footer_es_recurrente:
                imagen_pie = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(
                f"Pie de página gráfico compuesto extraído ({len(footer_rects)} elementos): {dest_img.name}"
                if footer_es_recurrente
                else f"Banner inferior compuesto extraído ({len(footer_rects)} elementos): {dest_img.name}"
            )

        # Garantizar márgenes seguros cuando hay activos gráficos recurrentes en header/footer
        if imagen_encabezado and margen_sup < 1.15:
            margen_sup = 1.15
        if imagen_pie and margen_inf < 1.05:
            margen_inf = 1.05

        # 4c. Logo de portada (solo zona superior/media-alta con proporción de logo, no títulos anchos)
        candidatos_logo = []
        for xref_p, r_p in portada_imgs:
            yc = (r_p.y0 + r_p.y1) / 2.0
            ratio = (r_p.width / r_p.height) if r_p.height > 0 else 99.0
            if yc < h_pt * 0.45 and 0.4 <= ratio <= 2.8 and r_p.width >= 36.0:
                candidatos_logo.append((yc, xref_p))
        if candidatos_logo:
            candidatos_logo.sort()
            _, xref_l = candidatos_logo[0]
            extr = meta_img[xref_l]
            ext = "." + str(extr.get("ext", "png")).lower().replace("jpeg", "jpg")
            dest_img = carpeta_tema / f"logo_portada{ext}"
            dest_img.write_bytes(extr["image"])
            logo_portada = dest_img.name
            imagenes_extraidas.append(dest_img)
            detalles.append(f"Logo de portada extraído: {dest_img.name}")

        # 4d. Fallback vectorial para encabezados y pies dibujados sin imágenes raster
        vec_hf = _detectar_vectores_recurrentes_hf(paginas_muestra, indices_muestra, min_reps, w_pt, h_pt)
        estilo_encabezado = str(vec_hf["estilo_encabezado"])
        if not imagen_encabezado:
            if estilo_encabezado in ("acento_derecho", "linea_inferior"):
                if vec_hf["hdr_en_p0"]:
                    mostrar_encabezado_en_portada = True
                detalles.append(f"Estilo de encabezado vectorial detectado: {estilo_encabezado}")
            elif vec_hf["hdr_clip"] is not None:
                hx0, hy0, hx1, hy1 = vec_hf["hdr_clip"]
                clip_h = pymupdf.Rect(max(0.0, hx0 - 2.0), max(0.0, hy0 - 2.0), min(w_pt, hx1 + 2.0), min(h_pt, hy1 + 2.0))
                pix_h = p0.get_pixmap(clip=clip_h, dpi=300)
                dest_h = carpeta_tema / "header.png"
                pix_h.save(str(dest_h))
                imagen_encabezado = dest_h.name
                imagenes_extraidas.append(dest_h)
                mostrar_encabezado_en_portada = bool(vec_hf["hdr_en_p0"])
                detalles.append(f"Encabezado vectorial extraído a 300 DPI: {dest_h.name}")

        if not imagen_pie and vec_hf["ftr_clip"] is not None:
            fx0, fy0, fx1, fy1 = vec_hf["ftr_clip"]
            clip_f = pymupdf.Rect(max(0.0, fx0 - 2.0), max(0.0, fy0 - 2.0), min(w_pt, fx1 + 2.0), min(h_pt, fy1 + 2.0))
            pix_f = p0.get_pixmap(clip=clip_f, dpi=300)
            dest_f = carpeta_tema / "footer.png"
            pix_f.save(str(dest_f))
            imagen_pie = dest_f.name
            banner_inferior = banner_inferior or dest_f.name
            imagenes_extraidas.append(dest_f)
            mostrar_pie_en_portada = bool(vec_hf["ftr_en_p0"])
            if margen_inf < 1.05:
                margen_inf = 1.05
            detalles.append(f"Pie de página vectorial extraído a 300 DPI: {dest_f.name}")

        # 5. Encabezado y pie textual (si no hay imagen; exigir repetición si hay >= 3 páginas)
        min_reps_txt = 2 if len(paginas_muestra) >= 3 else 1
        encabezado_texto = ""
        if not imagen_encabezado and headers_txt:
            cand_hdr, cnt_hdr = headers_txt.most_common(1)[0]
            if cnt_hdr >= min_reps_txt:
                encabezado_texto = cand_hdr
        pie_texto = ""
        if not banner_inferior and footers_txt:
            cand_ftr, cnt_ftr = footers_txt.most_common(1)[0]
            if cnt_ftr >= min_reps_txt:
                pie_texto = cand_ftr

        # 6. Color primario (cascada: texto acento -> vectores -> activos gráficos -> fallback)
        if colores_acento_texto:
            color_primario = colores_acento_texto.most_common(1)[0][0]
            origen_color = "texto"
        elif colores_acento_vector:
            color_primario = colores_acento_vector.most_common(1)[0][0]
            origen_color = "vectores"
        else:
            color_img = _color_dominante_acento_en_imagenes(imagenes_extraidas)
            if color_img:
                color_primario = color_img
                origen_color = "identidad gráfica"
            else:
                color_primario = "#111827" if estilo_portada == "articulo" else "#1B365D"
                origen_color = "defecto"
        detalles.append(f"Color primario detectado ({origen_color}): {color_primario}")

        color_texto = colores_texto_oscuro.most_common(1)[0][0] if colores_texto_oscuro else "#141414"
        color_secundario = colores_secundarios.most_common(1)[0][0] if colores_secundarios else "#69737D"
        alineacion_cuerpo = "left" if parrafos_izquierda > parrafos_justificados else "justify"
        alineacion_portada = alins_portada_pdf.most_common(1)[0][0] if alins_portada_pdf else "right"
        norma_apa7_pdf = _inferir_norma_apa7(
            ancho_pagina=ancho_pagina,
            alto_pagina=alto_pagina,
            interlineado=interlineado,
            sangria_primera_linea=sangria_detectada,
            estilo_tabla=estilo_tabla,
            estilo_portada=estilo_portada,
        )

    # 7. Escribir theme.json y cargar como TemaDocumental validado
    datos_json = {
        "nombre": slug,
        "hereda": "paper" if estilo_portada == "articulo" else "apa7",
        "descripcion": f"Tema extraído automáticamente desde {archivo.name}.",
        "fuente": fuente,
        "tamano_cuerpo": tam_cuerpo,
        "tamano_h1": tam_h1,
        "tamano_h2": tam_h2,
        "tamano_h3": tam_h3,
        "interlineado": interlineado,
        "espacio_despues": espacio_despues,
        "sangria_primera_linea": sangria_detectada,
        "alineacion_cuerpo": alineacion_cuerpo,
        "h1_centrado": h1_centrado,
        "norma_apa7": norma_apa7_pdf,
        "margen_sup": margen_sup,
        "margen_inf": margen_inf,
        "margen_izq": margen_izq,
        "margen_der": margen_der,
        "ancho_pagina": ancho_pagina,
        "alto_pagina": alto_pagina,
        "estilo_portada": estilo_portada,
        "alineacion_portada": alineacion_portada,
        "estilo_encabezado": estilo_encabezado,
        "color_primario": color_primario,
        "color_texto": color_texto,
        "color_secundario": color_secundario,
        "estilo_tabla": estilo_tabla,
        "encabezado_texto": encabezado_texto,
        "pie_texto": pie_texto,
        "logo_portada": logo_portada,
        "banner_inferior": banner_inferior,
        "imagen_encabezado": imagen_encabezado,
        "imagen_pie": imagen_pie,
        "mostrar_encabezado_en_portada": mostrar_encabezado_en_portada,
        "mostrar_pie_en_portada": mostrar_pie_en_portada,
    }
    ruta_json = carpeta_tema / "theme.json"
    ruta_json.write_text(json.dumps(datos_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tema_cargado = temas.cargar_tema(ruta_json)

    return ResultadoExtraccion(
        ruta_json=ruta_json,
        tema=tema_cargado,
        imagenes_extraidas=imagenes_extraidas,
        detalles=detalles,
    )


def extraer_tema(
    ruta_archivo: Path | str,
    nombre: Optional[str] = None,
    *,
    destino: Optional[Path] = None,
    privado: bool = True,
) -> ResultadoExtraccion:
    """Extrae un tema documental desde un archivo .docx o .pdf detectando el formato automáticamente."""
    archivo = Path(ruta_archivo)
    ext = archivo.suffix.lower()
    if ext == ".docx":
        return extraer_tema_desde_docx(archivo, nombre=nombre, destino=destino, privado=privado)
    if ext == ".pdf":
        return extraer_tema_desde_pdf(archivo, nombre=nombre, destino=destino, privado=privado)
    raise ValueError(
        f"Formato no soportado para extracción de tema: {archivo.suffix or '(sin extensión)'}. "
        "Usa un archivo .docx o .pdf."
    )
