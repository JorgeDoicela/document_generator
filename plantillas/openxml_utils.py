# -*- coding: utf-8 -*-
"""Utilidades OpenXML (WordML) compartidas e idempotentes.

Centraliza la manipulación XML de bajo nivel para evitar duplicación entre motores
documentales (`apa_docx`, `formato_institucional`, `bloques`, `omml`, `visual`):
  - Fijación de fuentes en los 4 alfabetos (`w:rFonts`).
  - Configuración de idioma (`w:lang`) y valores por defecto (`w:docDefaults`).
  - Campos nativos de Word (`w:fldChar` / `w:instrText`, p. ej. `PAGE`, `TOC`).
  - Bordes (`w:tcBorders`) y sombreado (`w:shd`) de celdas eliminando nodos previos.
"""
from __future__ import annotations

from typing import Any, Optional

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import RGBColor

IDIOMA_DEFECTO = "es-ES"


def fijar_fuente_rpr(rpr: Any, nombre: str) -> None:
    """Fija `w:rFonts` en los 4 grupos de alfabetos WordML eliminando definiciones previas."""
    for viejo in rpr.findall(qn("w:rFonts")):
        rpr.remove(viejo)
    fuentes = OxmlElement("w:rFonts")
    for atributo in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fuentes.set(qn(atributo), nombre)
    rpr.insert(0, fuentes)


def fijar_fuente_run(run: Any, nombre: str) -> None:
    """Fija la fuente en un Run de python-docx y en sus 4 alfabetos WordML."""
    run.font.name = nombre
    fijar_fuente_rpr(run._element.get_or_add_rPr(), nombre)


def configurar_idioma_rpr(rpr: Any, idioma: str = IDIOMA_DEFECTO) -> None:
    """Fija `w:lang` en un `w:rPr` eliminando etiquetas previas."""
    for viejo in rpr.findall(qn("w:lang")):
        rpr.remove(viejo)
    lang = OxmlElement("w:lang")
    for atributo in ("w:val", "w:eastAsia", "w:bidi"):
        lang.set(qn(atributo), idioma)
    rpr.append(lang)


def configurar_doc_defaults(
    doc: Any,
    fuente: str,
    tamano_cuerpo: float,
    idioma: str = IDIOMA_DEFECTO,
) -> None:
    """Fija `w:docDefaults` (`rFonts`, `sz`, `szCs`, `lang`) para evitar herencia de Calibri."""
    styles_el = doc.styles.element
    doc_defaults = styles_el.find(qn("w:docDefaults"))
    if doc_defaults is None:
        doc_defaults = OxmlElement("w:docDefaults")
        styles_el.insert(0, doc_defaults)
    rpr_def = doc_defaults.find(qn("w:rPrDefault"))
    if rpr_def is None:
        rpr_def = OxmlElement("w:rPrDefault")
        doc_defaults.insert(0, rpr_def)
    rpr = rpr_def.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        rpr_def.append(rpr)

    fijar_fuente_rpr(rpr, fuente)
    half_pts = str(int(round(tamano_cuerpo * 2)))
    for tag in ("w:sz", "w:szCs"):
        for viejo in rpr.findall(qn(tag)):
            rpr.remove(viejo)
        el = OxmlElement(tag)
        el.set(qn("w:val"), half_pts)
        rpr.append(el)
    configurar_idioma_rpr(rpr, idioma)


def agregar_campo_word(
    parrafo: Any,
    instruccion: str,
    texto_previo: str = "",
    *,
    color: Optional[RGBColor] = None,
) -> Any:
    """Inserta un campo nativo WordML (`begin` -> `instrText` -> `separate` -> `end`)."""
    run = parrafo.add_run()
    inicio = OxmlElement("w:fldChar")
    inicio.set(qn("w:fldCharType"), "begin")
    inicio.set(qn("w:dirty"), "true")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruccion.strip()} "
    separa = OxmlElement("w:fldChar")
    separa.set(qn("w:fldCharType"), "separate")
    fin = OxmlElement("w:fldChar")
    fin.set(qn("w:fldCharType"), "end")

    run._r.append(inicio)
    run._r.append(instr)
    run._r.append(separa)
    if texto_previo:
        t = OxmlElement("w:t")
        t.text = texto_previo
        run._r.append(t)
    run._r.append(fin)
    if color is not None:
        run.font.color.rgb = color
    return run


def set_borde_celda(celda: Any, color: str = "CCCCCC", tam: str = "4") -> None:
    """Aplica bordes uniformes a una celda eliminando cualquier `w:tcBorders` previo."""
    tc_pr = celda._tc.get_or_add_tcPr()
    for viejo in tc_pr.findall(qn("w:tcBorders")):
        tc_pr.remove(viejo)
    bordes = OxmlElement("w:tcBorders")
    for lado in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{lado}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), tam)
        el.set(qn("w:color"), color)
        bordes.append(el)
    tc_pr.append(bordes)


def sombrear_celda(celda: Any, hexcolor: str = "F2F2F2") -> None:
    """Aplica sombreado sólido a una celda eliminando cualquier `w:shd` previo."""
    tc_pr = celda._tc.get_or_add_tcPr()
    for viejo in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(viejo)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexcolor)
    tc_pr.append(shd)
