# -*- coding: utf-8 -*-
"""Generación de tablas editoriales y bloques de código en WordML (sin dependencia de Pillow).

Extraído de `visual.py` para desacoplar la maquetación OpenXML pura del renderizado
de imágenes raster (PIL/matplotlib).
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import openxml_utils as _oxml
else:
    from . import openxml_utils as _oxml


class Temas:
    DARK = "dark"
    LIGHT = "light"


class EstilosTabla:
    """Catálogo de estilos formales para tablas académicas e institucionales.

    Opción 1: APA (Norma oficial APA 7.ª ed. - 3 líneas horizontales, cero verticales, fondo blanco).
    Opción 4: GRID (Cuadrícula institucional completa con bordes en todas las celdas y cabecera sombreada).
    """

    APA = "apa"                     # Opción 1: Norma Oficial APA 7
    APA_ESTRICTA = "apa"            # Alias canónico
    GRID = "grid"                   # Opción 4: Cuadrícula institucional completa
    INSTITUCIONAL = "grid"          # Alias institucional
    CUADRICULA = "grid"             # Alias descriptivo


def resolver_estilo_tabla(estilo: Optional[str] = None, defecto: str = EstilosTabla.APA) -> str:
    """Resuelve el estilo de tabla activo entre Opción 1 (APA) y Opción 4 (GRID).

    Prioridad:
    1. Argumento explícito `estilo`.
    2. Variable de entorno `ESTILO_TABLA`.
    3. Valor por defecto (`defecto`, normalmente EstilosTabla.APA o EstilosTabla.GRID).
    """
    val = estilo if estilo is not None else os.environ.get("ESTILO_TABLA", defecto)
    s = str(val).strip().lower()
    if s in ("grid", "institucional", "cuadricula", "4", "tabla_grid", "tabla_institucional"):
        return EstilosTabla.GRID
    return EstilosTabla.APA


def set_borde_celda_especifico(
    celda: Any,
    *,
    top: Optional[Dict[str, Any]] = None,
    bottom: Optional[Dict[str, Any]] = None,
    left: Optional[Dict[str, Any]] = None,
    right: Optional[Dict[str, Any]] = None,
) -> None:
    """Configura bordes específicos en los cuatro lados de una celda WordML (idempotente)."""
    tc_pr = celda._tc.get_or_add_tcPr()
    for viejo in tc_pr.findall(qn("w:tcBorders")):
        tc_pr.remove(viejo)
    bordes = OxmlElement("w:tcBorders")
    lados = {"top": top, "left": left, "bottom": bottom, "right": right}
    for nombre_lado, conf in lados.items():
        el = OxmlElement(f"w:{nombre_lado}")
        if conf is None or conf.get("val") == "none":
            el.set(qn("w:val"), "none")
        else:
            el.set(qn("w:val"), conf.get("val", "single"))
            el.set(qn("w:sz"), str(conf.get("sz", "4")))
            el.set(qn("w:color"), str(conf.get("color", "000000")))
            if "space" in conf:
                el.set(qn("w:space"), str(conf.get("space", "0")))
        bordes.append(el)
    tc_pr.append(bordes)


def sombrear_celda_word(celda: Any, hex_color: Optional[str]) -> None:
    """Aplica sombreado sólido a una celda WordML. Si hex_color es None, no aplica sombreado."""
    if not hex_color:
        return
    _oxml.sombrear_celda(celda, hex_color.lstrip("#"))


def agregar_texto_enriquecido_celda(
    parrafo: Any,
    texto: str,
    *,
    fuente: str = "Arial",
    tamano: float = 9.0,
    negrita_base: bool = False,
    cursiva_base: bool = False,
    color_rgb: Optional[RGBColor] = None,
) -> None:
    """Delega el renderizado de texto enriquecido en celdas al núcleo único en bloques.py."""
    if not texto:
        return
    if __package__ in (None, ""):
        import bloques as _bloques
    else:
        from . import bloques as _bloques
    _bloques.agregar_texto_enriquecido(
        parrafo,
        str(texto),
        fuente=fuente,
        tamano=tamano,
        negrita=negrita_base,
        cursiva=cursiva_base,
        color=color_rgb if color_rgb is not None else _bloques.NEGRO,
    )


def _calcular_anchos_proporcionales(
    encabezados: List[str],
    filas: List[List[Any]],
    ancho_total: float = 6.5,
) -> List[float]:
    """Calcula anchos de columna inteligentes en pulgadas según contenido y tokens indivisibles.

    Previene que identificadores largos (URIs, códigos) se partan a mitad de palabra en LibreOffice.
    """
    n_cols = len(encabezados)
    if n_cols == 0:
        return []

    pesos: List[float] = []
    minimos: List[float] = []
    for c in range(n_cols):
        celdas_col = [str(encabezados[c])] + [str(f[c]) for f in filas if c < len(f)]
        max_token = 0
        longs = []
        for txt in celdas_col:
            longs.append(len(txt))
            for tok in re.split(r"\s+", txt):
                if len(tok) > max_token:
                    max_token = len(tok)
        prom = sum(longs) / max(1, len(longs))
        min_col = max(0.55, min(2.4, max_token * 0.068 + 0.18))
        peso = max(prom * 0.75 + max_token * 0.65, 8.0)
        pesos.append(peso)
        minimos.append(min_col)

    suma_min = sum(minimos)
    if suma_min >= ancho_total:
        escala = ancho_total / suma_min
        return [round(m * escala, 3) for m in minimos]

    sobrante = ancho_total - suma_min
    suma_pesos = sum(pesos) or 1.0
    return [round(m + sobrante * (p / suma_pesos), 3) for m, p in zip(minimos, pesos, strict=False)]


def _fijar_ancho_celda_xml(celda: Any, pulgadas: float) -> None:
    """Establece w:tcW explícito en dxa (twips) para garantizar fidelidad en Word y LibreOffice."""
    twips = str(int(round(pulgadas * 1440)))
    tc_pr = celda._tc.get_or_add_tcPr()
    for previo in tc_pr.findall(qn("w:tcW")):
        tc_pr.remove(previo)
    tc_w = OxmlElement("w:tcW")
    tc_w.set(qn("w:w"), twips)
    tc_w.set(qn("w:type"), "dxa")
    tc_pr.append(tc_w)


def bloque_codigo_word(
    doc: Any,
    codigo: str,
    *,
    archivo: Optional[str] = None,
    lenguaje: str = "Pseudocódigo",
    tema: str = Temas.LIGHT,
) -> Any:
    """Inserta en un documento WordML una tabla de código con diseño editorial.

    Incluye barra superior con nombre de archivo, columna de numeración de línea
    y fondo temático adaptado.
    """
    modo = Temas.LIGHT if str(tema).lower() in ("light", "claro", "blanco") else Temas.DARK

    if modo == Temas.LIGHT:
        bg_header = "F1F5F9"
        bg_body = "F8FAFC"
        border_col = "CBD5E1"
        txt_header = RGBColor(71, 85, 105)
        txt_code = RGBColor(15, 23, 42)
        txt_num = RGBColor(148, 163, 184)
    else:
        bg_header = "24283B"
        bg_body = "1A1B26"
        border_col = "414868"
        txt_header = RGBColor(169, 177, 214)
        txt_code = RGBColor(192, 202, 245)
        txt_num = RGBColor(86, 95, 137)

    lineas = [linea.rstrip("\r\n") for linea in codigo.strip().splitlines()]
    total_lineas = len(lineas)

    tabla = doc.add_table(rows=2, cols=1)
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER
    tabla.autofit = False

    for fila_blk in tabla.rows:
        cant_split = OxmlElement("w:cantSplit")
        cant_split.set(qn("w:val"), "true")
        fila_blk._tr.get_or_add_trPr().append(cant_split)

    c_head = tabla.rows[0].cells[0]
    c_head.width = Inches(6.5)
    _oxml.sombrear_celda(c_head, bg_header)
    _oxml.set_borde_celda(c_head, color=border_col)
    p_head = c_head.paragraphs[0]
    p_head.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_head.paragraph_format.space_before = Pt(4)
    p_head.paragraph_format.space_after = Pt(4)
    p_head.paragraph_format.keep_with_next = True

    etiqueta = f"  {archivo}  [{lenguaje}]" if archivo else f"  [{lenguaje}]"
    r_h = p_head.add_run(etiqueta)
    _oxml.fijar_fuente_run(r_h, "Consolas")
    r_h.font.size = Pt(9)
    r_h.bold = True
    r_h.font.color.rgb = txt_header

    c_body = tabla.rows[1].cells[0]
    c_body.width = Inches(6.5)
    _oxml.sombrear_celda(c_body, bg_body)
    _oxml.set_borde_celda(c_body, color=border_col)

    ancho_num = len(str(total_lineas))
    p_body = c_body.paragraphs[0]
    p_body.paragraph_format.space_before = Pt(4)
    p_body.paragraph_format.space_after = Pt(4)
    p_body.paragraph_format.line_spacing = 1.05

    for idx, linea in enumerate(lineas, start=1):
        if idx > 1:
            p_linea = c_body.add_paragraph()
            p_linea.paragraph_format.space_before = Pt(0)
            p_linea.paragraph_format.space_after = Pt(0)
            p_linea.paragraph_format.line_spacing = 1.05
        else:
            p_linea = p_body

        num_str = f" {str(idx).rjust(ancho_num)} │ "
        r_num = p_linea.add_run(num_str)
        _oxml.fijar_fuente_run(r_num, "Consolas")
        r_num.font.size = Pt(8.5)
        r_num.font.color.rgb = txt_num

        r_code = p_linea.add_run(linea)
        _oxml.fijar_fuente_run(r_code, "Consolas")
        r_code.font.size = Pt(8.5)
        r_code.font.color.rgb = txt_code

    p_sep = doc.add_paragraph()
    p_sep.paragraph_format.space_before = Pt(2)
    p_sep.paragraph_format.space_after = Pt(4)
    return tabla


def tabla_estilizada(
    doc: Any,
    encabezados: List[str],
    filas: List[List[Any]],
    *,
    estilo: Optional[str] = None,
    anchos: Optional[List[float]] = None,
    numero_tabla: Optional[Union[int, str]] = None,
    titulo_tabla: Optional[str] = None,
    nota_pie: Optional[str] = None,
    fuente: str = "Arial",
    tamano_cabecera: float = 9.5,
    tamano_cuerpo: float = 9.0,
) -> Any:
    """Genera una tabla con diseño editorial académico en WordML.

    Soporta las dos opciones autorizadas del repositorio:
    - Opción 1 (EstilosTabla.APA): Norma oficial APA 7.ª ed. (3 líneas horizontales, cero verticales, fondo blanco).
    - Opción 4 (EstilosTabla.GRID): Cuadrícula institucional completa con bordes en cada celda y cabecera sombreada.
    """
    estilo_activo = resolver_estilo_tabla(estilo, defecto=EstilosTabla.APA)

    es_apa_tnr = estilo_activo == EstilosTabla.APA and fuente.lower() == "times new roman"
    tam_rotulo = 12.0 if es_apa_tnr else 10.5
    col_rotulo = RGBColor(0, 0, 0) if es_apa_tnr else RGBColor(20, 20, 20)
    col_titulo = RGBColor(0, 0, 0) if es_apa_tnr else RGBColor(40, 40, 40)

    if numero_tabla is not None:
        p_num = doc.add_paragraph()
        p_num.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_num.paragraph_format.space_before = Pt(12)
        p_num.paragraph_format.space_after = Pt(0 if es_apa_tnr else 2)
        p_num.paragraph_format.line_spacing = 2.0 if es_apa_tnr else 1.15
        p_num.paragraph_format.keep_with_next = True
        p_num.paragraph_format.widow_control = True
        r_num = p_num.add_run(f"Tabla {numero_tabla}")
        _oxml.fijar_fuente_run(r_num, fuente)
        r_num.font.size = Pt(tam_rotulo)
        r_num.bold = True
        r_num.font.color.rgb = col_rotulo

    if titulo_tabla:
        p_tit = doc.add_paragraph()
        p_tit.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_tit.paragraph_format.space_before = Pt(0)
        p_tit.paragraph_format.space_after = Pt(6)
        p_tit.paragraph_format.line_spacing = 2.0 if es_apa_tnr else 1.15
        p_tit.paragraph_format.keep_with_next = True
        p_tit.paragraph_format.widow_control = True
        r_tit = p_tit.add_run(titulo_tabla)
        _oxml.fijar_fuente_run(r_tit, fuente)
        r_tit.font.size = Pt(tam_rotulo)
        r_tit.italic = True
        r_tit.font.color.rgb = col_titulo

    anchos_efectivos = list(anchos) if anchos is not None else _calcular_anchos_proporcionales(encabezados, filas)

    total_filas_datos = len(filas)
    t = doc.add_table(rows=1, cols=len(encabezados))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False

    tbl_pr = t._tbl.tblPr
    for prev_l in tbl_pr.findall(qn("w:tblLayout")):
        tbl_pr.remove(prev_l)
    tbl_layout = OxmlElement("w:tblLayout")
    tbl_layout.set(qn("w:type"), "fixed")
    tbl_pr.append(tbl_layout)

    for prev_w in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(prev_w)
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:w"), str(int(round(sum(anchos_efectivos) * 1440))))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_pr.append(tbl_w)

    tbl_grid = t._tbl.tblGrid
    if tbl_grid is not None:
        for gc in list(tbl_grid):
            tbl_grid.remove(gc)
        for w_col in anchos_efectivos:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w_col * 1440))))
            tbl_grid.append(gc)

    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)

    no_partir_head = OxmlElement("w:cantSplit")
    no_partir_head.set(qn("w:val"), "true")
    tr_pr.append(no_partir_head)

    color_txt_head = RGBColor(20, 20, 20)
    borde_h_fuerte = {"val": "single", "sz": "8", "color": "222222"}
    borde_h_medio = {"val": "single", "sz": "6", "color": "222222"}

    for i, texto in enumerate(encabezados):
        celda = t.rows[0].cells[i]
        if i < len(anchos_efectivos):
            celda.width = Inches(anchos_efectivos[i])
            _fijar_ancho_celda_xml(celda, anchos_efectivos[i])

        if estilo_activo == EstilosTabla.APA:
            set_borde_celda_especifico(celda, top=borde_h_fuerte, bottom=borde_h_medio)
        else:
            b_grid_head = {"val": "single", "sz": "4", "color": "B0B0B0"}
            set_borde_celda_especifico(
                celda, top=b_grid_head, bottom=b_grid_head, left=b_grid_head, right=b_grid_head
            )
            sombrear_celda_word(celda, "E8E8E8")
            color_txt_head = RGBColor(20, 20, 20)

        p = celda.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.05
        agregar_texto_enriquecido_celda(
            p,
            str(texto),
            fuente=fuente,
            tamano=tamano_cabecera,
            negrita_base=True,
            color_rgb=color_txt_head,
        )

    cols_centradas = {
        c
        for c in range(1, len(encabezados))
        if filas
        and all(
            c < len(fl) and len(str(fl[c])) <= 12 and "\n" not in str(fl[c])
            for fl in filas
        )
    }

    for idx_f, fila in enumerate(filas):
        f = t.add_row()
        no_partir = OxmlElement("w:cantSplit")
        no_partir.set(qn("w:val"), "true")
        f._tr.get_or_add_trPr().append(no_partir)

        es_ultima = idx_f == total_filas_datos - 1

        for i, val in enumerate(fila):
            celda = f.cells[i]
            if i < len(anchos_efectivos):
                celda.width = Inches(anchos_efectivos[i])
                _fijar_ancho_celda_xml(celda, anchos_efectivos[i])

            texto_celda = str(val)

            if estilo_activo == EstilosTabla.APA:
                if es_ultima:
                    set_borde_celda_especifico(celda, bottom=borde_h_fuerte)
                else:
                    set_borde_celda_especifico(celda)
            else:
                b_grid_celda = {"val": "single", "sz": "4", "color": "CCCCCC"}
                set_borde_celda_especifico(
                    celda, top=b_grid_celda, bottom=b_grid_celda, left=b_grid_celda, right=b_grid_celda
                )

            p = celda.paragraphs[0]
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.line_spacing = 1.05

            if i in cols_centradas:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT

            agregar_texto_enriquecido_celda(
                p,
                texto_celda,
                fuente=fuente,
                tamano=tamano_cuerpo,
                negrita_base=(i == 0 and estilo_activo in (EstilosTabla.APA, EstilosTabla.GRID)),
                color_rgb=RGBColor(30, 30, 30),
            )

    if nota_pie:
        p_nota = doc.add_paragraph()
        p_nota.paragraph_format.space_before = Pt(4)
        p_nota.paragraph_format.space_after = Pt(12)
        p_nota.paragraph_format.line_spacing = 1.0
        r_n1 = p_nota.add_run("Nota. ")
        _oxml.fijar_fuente_run(r_n1, fuente)
        r_n1.font.size = Pt(8.5)
        r_n1.italic = True
        r_n1.font.color.rgb = RGBColor(70, 70, 70)

        r_n2 = p_nota.add_run(nota_pie)
        _oxml.fijar_fuente_run(r_n2, fuente)
        r_n2.font.size = Pt(8.5)
        r_n2.font.color.rgb = RGBColor(70, 70, 70)
    else:
        p_post = doc.add_paragraph()
        p_post.paragraph_format.space_before = Pt(0)
        p_post.paragraph_format.space_after = Pt(8)

    return t
