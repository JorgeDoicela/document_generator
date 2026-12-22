# -*- coding: utf-8 -*-
"""Motor Documental Institucional y Multi-Propósito configurable por temas.

Permite generar documentos bajo el estándar APA 7 o con identidad institucional
propia mediante objetos TemaDocumental (preset `apa7` o archivos `theme.json`).
"""
import datetime
import re
import sys
from pathlib import Path
from typing import Any, List, Optional, Sequence, Union

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from estilos import temas  # type: ignore[import-not-found]
    from nucleo import config  # type: ignore[import-not-found]
    from nucleo.bibliografia import Bibliografia  # type: ignore[import-not-found]
    from nucleo.motor_base import (  # type: ignore[import-not-found]
        PREFIJO_MARCA,
        SUFIJO_TRANSVERSAL,
        marcar_elemento,
        normalizar_criterios,
        registrar_motor,
    )
    from wordml import bloques, omml  # type: ignore[import-not-found]
    from wordml import openxml_utils as _oxml  # type: ignore[import-not-found]
else:
    from ..estilos import temas
    from ..nucleo import config
    from ..nucleo.bibliografia import Bibliografia
    from ..nucleo.motor_base import (
        PREFIJO_MARCA,
        SUFIJO_TRANSVERSAL,
        marcar_elemento,
        normalizar_criterios,
        registrar_motor,
    )
    from . import bloques, omml
    from . import openxml_utils as _oxml

TemaRef = Union[str, Path, temas.TemaDocumental]


def _tema_de_doc(doc: Any, tema: Optional[TemaRef] = None) -> temas.TemaDocumental:
    if tema is not None:
        return temas.cargar_tema(tema)
    meta = getattr(doc, "_rubric_driven", None)
    if isinstance(meta, dict) and isinstance(meta.get("tema"), temas.TemaDocumental):
        return meta["tema"]
    return temas.cargar_tema("apa7")


def _set_numero_pagina(parrafo: Any, tema: temas.TemaDocumental) -> None:
    """Inserta campo nativo de Word PAGE con texto opcional de pie de página."""
    if tema.estilo_portada == "articulo" and not tema.pie_texto:
        parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    else:
        parrafo.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if tema.pie_texto:
        r_txt = parrafo.add_run(f"{tema.pie_texto}   |   ")
        bloques.fijar_fuente_run(r_txt, tema.fuente)
        r_txt.font.size = Pt(9.0)
        r_txt.font.color.rgb = tema.rgb_secundario()

    run = _oxml.agregar_campo_word(parrafo, "PAGE")
    bloques.fijar_fuente_run(run, tema.fuente)
    run.font.size = Pt(9.5)
    run.font.color.rgb = tema.rgb_secundario()


def _borde_inferior_parrafo(parrafo: Any, color_hex: str = "D1D5DB", sz: str = "6") -> None:
    """Agrega una línea horizontal discreta debajo de un párrafo (divisor editorial / running header)."""
    p_pr = parrafo._p.get_or_add_pPr()
    for viejo in p_pr.findall(qn("w:pBdr")):
        p_pr.remove(viejo)
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), "4")
    bottom.set(qn("w:color"), color_hex.lstrip("#"))
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def _borde_superior_parrafo(parrafo: Any, color_hex: str = "D1D5DB", sz: str = "4") -> None:
    """Agrega una línea horizontal discreta encima de un párrafo (pie de primera página estilo preprint)."""
    p_pr = parrafo._p.get_or_add_pPr()
    for viejo in p_pr.findall(qn("w:pBdr")):
        p_pr.remove(viejo)
    p_bdr = OxmlElement("w:pBdr")
    top = OxmlElement("w:top")
    top.set(qn("w:val"), "single")
    top.set(qn("w:sz"), sz)
    top.set(qn("w:space"), "4")
    top.set(qn("w:color"), color_hex.lstrip("#"))
    p_bdr.append(top)
    p_pr.append(p_bdr)


def _aplicar_estilos_base(doc: Any, t: temas.TemaDocumental) -> None:
    """Sincroniza docDefaults y los estilos nativos de Word (Normal, Heading 1..5, List Bullet) con el tema."""
    _oxml.configurar_doc_defaults(doc, t.fuente, t.tamano_cuerpo)

    if "Normal" in doc.styles:
        normal = doc.styles["Normal"]
        normal.font.name = t.fuente
        normal.font.size = Pt(t.tamano_cuerpo)
        normal.font.color.rgb = t.rgb_texto()
        rpr_normal = normal.element.get_or_add_rPr()
        _oxml.fijar_fuente_rpr(rpr_normal, t.fuente)
        _oxml.configurar_idioma_rpr(rpr_normal)
        normal.paragraph_format.line_spacing = t.interlineado
        normal.paragraph_format.space_after = Pt(t.espacio_despues)
        normal.paragraph_format.widow_control = True

    tams_h = {
        1: t.tamano_h1,
        2: t.tamano_h2,
        3: t.tamano_h3,
        4: t.tamano_cuerpo,
        5: t.tamano_cuerpo,
    }
    for nivel in (1, 2, 3, 4, 5):
        clave = f"Heading {nivel}"
        if clave not in doc.styles:
            continue
        est = doc.styles[clave]
        est.font.name = t.fuente
        est.font.size = Pt(tams_h[nivel])
        est.font.bold = True
        est.font.italic = nivel in (3, 5)
        est.font.color.rgb = t.rgb_primario() if (nivel == 1 and t.h1_color_primario) else t.rgb_texto()
        _oxml.fijar_fuente_rpr(est.element.get_or_add_rPr(), t.fuente)
        pf = est.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER if (nivel == 1 and t.h1_centrado) else WD_ALIGN_PARAGRAPH.LEFT
        pf.line_spacing = t.interlineado
        pf.space_before = Pt(0) if t.norma_apa7 else Pt(14 if nivel == 1 else 10)
        pf.space_after = Pt(0) if t.norma_apa7 else Pt(4)
        pf.keep_with_next = True
        pf.widow_control = True
        pf.first_line_indent = Inches(0.5) if (t.norma_apa7 and nivel in (4, 5)) else Inches(0)

    if "List Bullet" in doc.styles:
        vinietas = doc.styles["List Bullet"]
        vinietas.font.name = t.fuente
        vinietas.font.color.rgb = t.rgb_texto()
        vinietas.paragraph_format.widow_control = True


def _hex_sin_almohadilla(rgb: temas.RGBTuple) -> str:
    return f"{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _quitar_bordes_tabla(tabla: Any) -> None:
    """Elimina todos los bordes de una tabla OpenXML (usada para maquetación de header/footer)."""
    tbl_pr = tabla._tbl.tblPr
    for viejo in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(viejo)
    bdr = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{lado}")
        el.set(qn("w:val"), "none")
        el.set(qn("w:sz"), "0")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "auto")
        bdr.append(el)
    tbl_pr.append(bdr)


def _limpiar_contenedor_hf(contenedor: Any) -> None:
    """Limpia párrafos y tablas existentes de un header o footer manteniendo un párrafo vacío válido."""
    el = contenedor._element
    for child in list(el):
        el.remove(child)
    el.append(OxmlElement("w:p"))


def _fijar_grid_tabla(tabla: Any, anchos_pulgadas: Sequence[float], *, alineacion: Optional[str] = None) -> None:
    """Sincroniza <w:tblPr> (tblW, jc, tblLayout) y <w:tblGrid> en dxa para Word y LibreOffice."""
    tbl = tabla._tbl
    tbl_pr = tbl.tblPr
    if tbl_pr is None:
        tbl_pr = OxmlElement("w:tblPr")
        tbl.insert(0, tbl_pr)

    total_dxa = sum(int(round(a * 1440)) for a in anchos_pulgadas)

    # Eliminar duplicados creados por python-docx (<w:tblW w:type="auto"/>, <w:tblLayout/>, <w:jc/>)
    for tag in ("w:tblW", "w:jc", "w:tblLayout"):
        for viejo in tbl_pr.findall(qn(tag)):
            tbl_pr.remove(viejo)

    # Insertar en el orden ECMA-376: tblW -> jc -> ... -> tblLayout
    tbl_w = OxmlElement("w:tblW")
    tbl_w.set(qn("w:w"), str(total_dxa))
    tbl_w.set(qn("w:type"), "dxa")
    tbl_pr.insert(0, tbl_w)

    if alineacion:
        jc = OxmlElement("w:jc")
        jc.set(qn("w:val"), alineacion)
        tbl_pr.insert(1, jc)

    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)

    for viejo in tbl.findall(qn("w:tblGrid")):
        tbl.remove(viejo)
    grid = OxmlElement("w:tblGrid")
    for ancho in anchos_pulgadas:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(int(round(ancho * 1440))))
        grid.append(col)
    idx = list(tbl).index(tbl_pr) + 1
    tbl.insert(idx, grid)


def _establecer_celda_fija(celda: Any, ancho_pulgadas: float, *, valign: str = "center", padding_lr: int = 0) -> None:
    tc_pr = celda._tc.get_or_add_tcPr()
    for viejo in tc_pr.findall(qn("w:tcW")):
        tc_pr.remove(viejo)
    tc_w = OxmlElement("w:tcW")
    tc_w.set(qn("w:w"), str(int(round(ancho_pulgadas * 1440))))
    tc_w.set(qn("w:type"), "dxa")
    tc_pr.append(tc_w)

    for viejo in tc_pr.findall(qn("w:vAlign")):
        tc_pr.remove(viejo)
    v_el = OxmlElement("w:vAlign")
    v_el.set(qn("w:val"), valign)
    tc_pr.append(v_el)

    for viejo in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(viejo)
    mar = OxmlElement("w:tcMar")
    for lado, val in (("top", 20), ("bottom", 20), ("left", padding_lr), ("right", padding_lr)):
        m = OxmlElement(f"w:{lado}")
        m.set(qn("w:w"), str(val))
        m.set(qn("w:type"), "dxa")
        mar.append(m)
    tc_pr.append(mar)


def _construir_encabezado_acento_derecho(
    hdr: Any,
    linea_sup: str,
    linea_inf: str,
    tema: temas.TemaDocumental,
    ancho_util: float,
) -> None:
    """Construye un encabezado institucional vectorial alineado a la derecha con franja vertical de acento."""
    _limpiar_contenedor_hf(hdr)
    # Eliminar el párrafo vacío inicial después de agregar la tabla para no añadir altura extra
    p_inicial = hdr.paragraphs[0]

    ancho_barra = 0.14
    ancho_texto = min(2.35, max(1.6, ancho_util - ancho_barra - 0.1))
    ancho_total = ancho_texto + ancho_barra

    tbl = hdr.add_table(rows=1, cols=2, width=Inches(ancho_total))
    tbl.autofit = False
    _quitar_bordes_tabla(tbl)
    _fijar_grid_tabla(tbl, (ancho_texto, ancho_barra), alineacion="right")

    # Fijar altura mínima limpia para la franja vertical de acento
    tr_pr = tbl.rows[0]._tr.get_or_add_trPr()
    tr_h = OxmlElement("w:trHeight")
    tr_h.set(qn("w:val"), str(int(round(0.56 * 1440))))
    tr_h.set(qn("w:hRule"), "atLeast")
    tr_pr.append(tr_h)

    c_txt, c_bar = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
    _establecer_celda_fija(c_txt, ancho_texto, valign="top", padding_lr=100)
    _establecer_celda_fija(c_bar, ancho_barra, valign="center", padding_lr=0)

    # Sombreado sólido de la barra vertical institucional
    tc_pr_bar = c_bar._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), _hex_sin_almohadilla(tema.color_primario))
    tc_pr_bar.append(shd)
    p_bar = c_bar.paragraphs[0]
    p_bar.paragraph_format.space_before = Pt(0)
    p_bar.paragraph_format.space_after = Pt(0)
    p_bar.paragraph_format.line_spacing = 1.0

    # Texto superior (ej. Unidad 1 / Materia) e inferior (ej. Actividades de aprendizaje / Taller)
    p_sup = c_txt.paragraphs[0]
    p_sup.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_sup.paragraph_format.space_before = Pt(0)
    p_sup.paragraph_format.space_after = Pt(1)
    p_sup.paragraph_format.line_spacing = 1.05
    if linea_sup:
        r_sup = p_sup.add_run(linea_sup)
        bloques.fijar_fuente_run(r_sup, tema.fuente)
        r_sup.font.size = Pt(13.0)
        r_sup.font.color.rgb = tema.rgb_texto()

    if linea_inf:
        p_inf = c_txt.add_paragraph()
        p_inf.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_inf.paragraph_format.space_before = Pt(0)
        p_inf.paragraph_format.space_after = Pt(0)
        p_inf.paragraph_format.line_spacing = 1.05
        r_inf = p_inf.add_run(linea_inf)
        bloques.fijar_fuente_run(r_inf, tema.fuente)
        r_inf.font.size = Pt(9.5)
        r_inf.font.color.rgb = tema.rgb_secundario()

    # Quitar el párrafo vacío previo a la tabla para no empujar el encabezado hacia abajo
    parent = p_inicial._p.getparent()
    if parent is not None:
        parent.remove(p_inicial._p)


def _construir_pie_con_imagen(
    ftr: Any,
    img_pie: Path,
    tema: temas.TemaDocumental,
    ancho_util: float,
    *,
    incluir_pagina: bool = True,
) -> None:
    """Inserta un pie de página institucional con banner gráfico a la izquierda y número de página a la derecha."""
    _limpiar_contenedor_hf(ftr)
    p_inicial = ftr.paragraphs[0]

    ancho_pag = 0.65 if incluir_pagina else 0.15
    ancho_img_celda = max(2.0, ancho_util - ancho_pag)
    ancho_pic = min(4.95, ancho_img_celda - 0.15)

    tbl = ftr.add_table(rows=1, cols=2, width=Inches(ancho_util))
    tbl.autofit = False
    _quitar_bordes_tabla(tbl)
    _fijar_grid_tabla(tbl, (ancho_img_celda, ancho_pag))

    c_img, c_num = tbl.rows[0].cells[0], tbl.rows[0].cells[1]
    _establecer_celda_fija(c_img, ancho_img_celda, valign="bottom", padding_lr=0)
    _establecer_celda_fija(c_num, ancho_pag, valign="bottom", padding_lr=0)

    p_img = c_img.paragraphs[0]
    p_img.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_img.paragraph_format.space_before = Pt(0)
    p_img.paragraph_format.space_after = Pt(0)
    p_img.paragraph_format.line_spacing = 1.0
    p_img.add_run().add_picture(str(img_pie), width=Inches(ancho_pic))

    p_num = c_num.paragraphs[0]
    p_num.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_num.paragraph_format.space_before = Pt(0)
    p_num.paragraph_format.space_after = Pt(0)
    p_num.paragraph_format.line_spacing = 1.0
    if incluir_pagina:
        run_pg = _oxml.agregar_campo_word(p_num, "PAGE")
        bloques.fijar_fuente_run(run_pg, tema.fuente)
        run_pg.font.size = Pt(9.5)
        run_pg.font.color.rgb = tema.rgb_secundario()

    parent = p_inicial._p.getparent()
    if parent is not None:
        parent.remove(p_inicial._p)


def _aplicar_encabezado_en_contenedor(
    hdr: Any,
    t: temas.TemaDocumental,
    ancho_util: float,
    *,
    imagen_header: Optional[Path] = None,
    titulo_corriente: Optional[str] = None,
    encabezado_titulo: Optional[str] = None,
    encabezado_subtitulo: Optional[str] = None,
) -> None:
    """Aplica el encabezado correspondiente al tema (acento derecho vectorial, imagen o texto)."""
    if t.estilo_encabezado == "acento_derecho":
        sup = (encabezado_titulo if encabezado_titulo is not None else t.encabezado_texto).strip()
        inf = (encabezado_subtitulo if encabezado_subtitulo is not None else t.encabezado_subtitulo).strip()
        if not sup and titulo_corriente:
            sup = titulo_corriente.strip()
        if len(sup) > 42:
            sup = sup[:39].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."
        if len(inf) > 55:
            inf = inf[:52].rsplit(" ", 1)[0].rstrip(" ,;:-") + "..."
        _construir_encabezado_acento_derecho(hdr, sup, inf, t, ancho_util)
        return

    _limpiar_contenedor_hf(hdr)
    header_p = hdr.paragraphs[0]
    header_p.alignment = WD_ALIGN_PARAGRAPH.CENTER if t.estilo_portada == "articulo" else WD_ALIGN_PARAGRAPH.RIGHT
    header_p.paragraph_format.space_after = Pt(4)

    img = imagen_header or t.resolver_activo(t.imagen_encabezado)
    if img and img.exists():
        header_p.add_run().add_picture(str(img), width=Inches(1.15))
    elif t.encabezado_texto or (t.estilo_encabezado == "linea_inferior" and (encabezado_titulo or titulo_corriente)) or (t.estilo_portada == "articulo" and titulo_corriente):
        texto_hdr = (
            encabezado_titulo
            if (t.estilo_encabezado == "linea_inferior" and encabezado_titulo)
            else (t.encabezado_texto or (titulo_corriente or ""))
        )
        if len(texto_hdr) > 85:
            texto_hdr = texto_hdr[:82].rstrip() + "..."
        r_h = header_p.add_run(texto_hdr)
        bloques.fijar_fuente_run(r_h, t.fuente)
        r_h.font.size = Pt(8.5)
        r_h.font.color.rgb = t.rgb_secundario()
        if t.estilo_encabezado == "linea_inferior":
            _borde_inferior_parrafo(header_p, _hex_sin_almohadilla(t.color_primario), sz="6")
        elif t.estilo_portada == "articulo":
            _borde_inferior_parrafo(header_p, "D1D5DB", sz="4")


def configurar_pagina(
    doc: Any,
    tema: TemaRef = "apa7",
    imagen_header: Optional[Path] = None,
    titulo_corriente: Optional[str] = None,
    encabezado_titulo: Optional[str] = None,
    encabezado_subtitulo: Optional[str] = None,
) -> Any:
    """Configura estilos base, tamaño de hoja, márgenes, encabezado y pie según el tema."""
    t = temas.cargar_tema(tema)
    doc.__dict__.setdefault("_rubric_driven", {})["tema"] = t
    _aplicar_estilos_base(doc, t)

    img_pie = t.resolver_activo(t.imagen_pie)
    tiene_encabezado_alto = t.estilo_encabezado == "acento_derecho" or bool(
        imagen_header or t.resolver_activo(t.imagen_encabezado)
    )
    margen_sup = max(t.margen_sup, 1.12) if t.estilo_encabezado == "acento_derecho" else t.margen_sup
    margen_inf = max(t.margen_inf, 1.05) if (img_pie and img_pie.exists()) else t.margen_inf

    sec = doc.sections[0]
    sec.page_width = Inches(t.ancho_pagina)
    sec.page_height = Inches(t.alto_pagina)
    sec.top_margin = Inches(margen_sup)
    sec.bottom_margin = Inches(margen_inf)
    sec.left_margin = Inches(t.margen_izq)
    sec.right_margin = Inches(t.margen_der)

    dist_hdr = (
        t.distancia_encabezado
        if t.distancia_encabezado is not None
        else (0.30 if t.estilo_encabezado == "acento_derecho" else 0.55)
    )
    dist_ftr = (
        t.distancia_pie
        if t.distancia_pie is not None
        else (0.28 if (img_pie and img_pie.exists()) else 0.55)
    )
    sec.header_distance = Inches(dist_hdr)
    sec.footer_distance = Inches(dist_ftr)
    sec.different_first_page_header_footer = True

    ancho_util = max(3.5, t.ancho_pagina - t.margen_izq - t.margen_der)

    # Encabezado de páginas interiores
    _aplicar_encabezado_en_contenedor(
        sec.header,
        t,
        ancho_util,
        imagen_header=imagen_header,
        titulo_corriente=titulo_corriente,
        encabezado_titulo=encabezado_titulo,
        encabezado_subtitulo=encabezado_subtitulo,
    )

    # Encabezado de portada (cuando el tema institucional lo lleva en todas las páginas)
    if t.mostrar_encabezado_en_portada and t.estilo_portada != "articulo" and tiene_encabezado_alto:
        _aplicar_encabezado_en_contenedor(
            sec.first_page_header,
            t,
            ancho_util,
            imagen_header=imagen_header,
            titulo_corriente=titulo_corriente,
            encabezado_titulo=encabezado_titulo,
            encabezado_subtitulo=encabezado_subtitulo,
        )

    # Pie de página (imagen institucional recurrente + número de página, o numeración estándar)
    if img_pie and img_pie.exists():
        _construir_pie_con_imagen(sec.footer, img_pie, t, ancho_util, incluir_pagina=True)
        if t.mostrar_pie_en_portada and t.estilo_portada != "articulo":
            _construir_pie_con_imagen(sec.first_page_footer, img_pie, t, ancho_util, incluir_pagina=False)
    else:
        footer_p = sec.footer.paragraphs[0]
        footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for r in list(footer_p.runs):
            p_el = r._r.getparent()
            if p_el is not None:
                p_el.remove(r._r)
        _set_numero_pagina(footer_p, t)
    return doc


def aplicar_portada(
    doc: Any,
    *,
    titulo: str,
    subtitulo: str = "",
    tema: TemaRef = "apa7",
    institucion: Optional[str] = None,
    organizacion: Optional[str] = None,
    docente: Optional[str] = None,
    periodo: Optional[str] = None,
    modalidad: Optional[str] = None,
    grupo: Optional[str] = None,
    integrantes: Optional[Union[str, Sequence[str]]] = None,
    tarea: Optional[Union[Path, str]] = None,
    resumen: Optional[str] = None,
    palabras_clave: Optional[Sequence[str]] = None,
    enlaces: Optional[Union[str, Sequence[str]]] = None,
    contacto: Optional[str] = None,
    unidad: Optional[str] = None,
    tipo_actividad: Optional[str] = None,
    encabezado_titulo: Optional[str] = None,
    encabezado_subtitulo: Optional[str] = None,
    espacio_superior: int = 90,
    espacio_inferior: int = 80,
) -> Any:
    """Construye una portada formal alineada al tema (individual, grupal o corporativa)."""
    t = temas.cargar_tema(tema)
    cfg: dict[str, str] = {}
    try:
        cfg = config.cargar()
    except config.ConfigError:
        pass

    if __package__ in (None, "") or "." not in __package__:
        from auditoria import ficha as _ficha_mod  # type: ignore[import-not-found]
    else:
        from ..auditoria import ficha as _ficha_mod

    t_obj = _ficha_mod.leer_tarea_opcional(tarea)
    grupo_excluido_tarea = False
    if t_obj is not None:
        if docente is None and t_obj.materia.docente:
            docente = t_obj.materia.docente
        if modalidad is None:
            modalidad = t_obj.modalidad
        if grupo is None:
            grupo = t_obj.grupo
            grupo_excluido_tarea = t_obj.grupo_excluido
        if integrantes is None and t_obj.integrantes:
            integrantes = t_obj.integrantes

    integ_arg: str | list[str] | tuple[str, ...] | None = (
        list(integrantes) if isinstance(integrantes, Sequence) and not isinstance(integrantes, str) else integrantes
    )
    es_grupal, grupo, lista_integrantes = _ficha_mod.normalizar_autoria(
        modalidad=modalidad,
        grupo=grupo,
        integrantes=integ_arg,
        cfg=cfg,
        defecto_autor="Autor",
        grupo_excluido=grupo_excluido_tarea,
    )

    hdr_sup = encabezado_titulo or unidad or (t.encabezado_texto or subtitulo or None)
    hdr_inf = encabezado_subtitulo or tipo_actividad or (t.encabezado_subtitulo or None)

    configurar_pagina(
        doc,
        tema=t,
        titulo_corriente=titulo,
        encabezado_titulo=hdr_sup,
        encabezado_subtitulo=hdr_inf,
    )

    inst_final = institucion or cfg.get("INSTITUCION", "")
    org_final = organizacion or cfg.get("CARRERA", "")
    doc_final = f"Docente: {docente}" if docente else ""
    per_final = periodo or f"{datetime.date.today().year}"

    # Modo artículo científico / preprint (estilo 2609.14858v2.pdf): cabecera directa en pág. 1 sin portada aparte
    if t.estilo_portada == "articulo":
        p_tit = doc.add_paragraph()
        p_tit.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_tit.paragraph_format.line_spacing = 1.12
        p_tit.paragraph_format.space_before = Pt(0)
        p_tit.paragraph_format.space_after = Pt(10)
        p_tit.paragraph_format.keep_with_next = True
        r_tit = p_tit.add_run(titulo)
        r_tit.bold = True
        bloques.fijar_fuente_run(r_tit, t.fuente)
        r_tit.font.size = Pt(20)
        r_tit.font.color.rgb = t.rgb_primario()

        autores_linea = ", ".join(lista_integrantes if es_grupal else lista_integrantes[:1])
        if es_grupal and grupo:
            autores_linea = f"{autores_linea} ({grupo})"
        p_aut = doc.add_paragraph()
        p_aut.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_aut.paragraph_format.line_spacing = 1.2
        p_aut.paragraph_format.space_before = Pt(0)
        p_aut.paragraph_format.space_after = Pt(3)
        p_aut.paragraph_format.keep_with_next = True
        r_aut = p_aut.add_run(autores_linea)
        r_aut.bold = True
        bloques.fijar_fuente_run(r_aut, t.fuente)
        r_aut.font.size = Pt(9.5)
        r_aut.font.color.rgb = t.rgb_texto()

        meta_partes = [x for x in (inst_final, org_final, subtitulo, doc_final, per_final) if x]
        p_af = doc.add_paragraph()
        p_af.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_af.paragraph_format.line_spacing = 1.15
        p_af.paragraph_format.space_before = Pt(0)
        p_af.paragraph_format.space_after = Pt(12 if resumen else 14)
        r_af = p_af.add_run("  ·  ".join(meta_partes))
        bloques.fijar_fuente_run(r_af, t.fuente)
        r_af.font.size = Pt(8.5)
        r_af.font.color.rgb = t.rgb_secundario()

        lista_enlaces: List[str] = []
        if isinstance(enlaces, str) and enlaces.strip():
            lista_enlaces = [x.strip() for x in enlaces.split("|") if x.strip()]
        elif isinstance(enlaces, Sequence):
            lista_enlaces = [str(x).strip() for x in enlaces if str(x).strip()]

        ultimo_bloque_cabecera = p_af
        if resumen:
            p_abs = doc.add_paragraph()
            p_abs.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p_abs.paragraph_format.line_spacing = 1.28
            p_abs.paragraph_format.space_before = Pt(0)
            p_abs.paragraph_format.space_after = Pt(6 if (palabras_clave or lista_enlaces) else 12)
            p_abs.paragraph_format.widow_control = True
            bloques.agregar_texto_enriquecido(
                p_abs,
                str(resumen).strip(),
                fuente=t.fuente,
                tamano=10.0,
                negrita=False,
                color=t.rgb_texto(),
            )
            ultimo_bloque_cabecera = p_abs
            if palabras_clave:
                p_kw = doc.add_paragraph()
                p_kw.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p_kw.paragraph_format.line_spacing = 1.15
                p_kw.paragraph_format.space_before = Pt(0)
                p_kw.paragraph_format.space_after = Pt(6 if lista_enlaces else 12)
                r_kl = p_kw.add_run("Palabras clave: ")
                r_kl.bold = True
                r_kl.italic = True
                bloques.fijar_fuente_run(r_kl, t.fuente)
                r_kl.font.size = Pt(9.0)
                r_kl.font.color.rgb = t.rgb_secundario()
                r_kv = p_kw.add_run(", ".join(str(k).strip() for k in palabras_clave if str(k).strip()))
                bloques.fijar_fuente_run(r_kv, t.fuente)
                r_kv.font.size = Pt(9.0)
                r_kv.font.color.rgb = t.rgb_secundario()
                ultimo_bloque_cabecera = p_kw

        if lista_enlaces:
            p_lnk = doc.add_paragraph()
            p_lnk.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p_lnk.paragraph_format.line_spacing = 1.15
            p_lnk.paragraph_format.space_before = Pt(0)
            p_lnk.paragraph_format.space_after = Pt(12)
            r_lnk = p_lnk.add_run("  |  ".join(lista_enlaces))
            bloques.fijar_fuente_run(r_lnk, "Courier New")
            r_lnk.font.size = Pt(8.5)
            r_lnk.font.color.rgb = t.rgb_secundario()
            ultimo_bloque_cabecera = p_lnk

        _borde_inferior_parrafo(ultimo_bloque_cabecera, "D1D5DB", sz="6")

        # Pie discreto solo en página 1 con separador superior fino (estilo preprint Google/arXiv)
        sec0 = doc.sections[0]
        p_fp = sec0.first_page_footer.paragraphs[0]
        p_fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_fp.paragraph_format.line_spacing = 1.15
        p_fp.paragraph_format.space_before = Pt(4)
        pie_lineas = []
        if contacto and str(contacto).strip():
            pie_lineas.append(f"Correspondencia: {str(contacto).strip()}")
        pie_p1 = " · ".join(x for x in (inst_final, per_final) if x)
        if pie_p1:
            pie_lineas.append(pie_p1)
        if pie_lineas:
            _borde_superior_parrafo(p_fp, "D1D5DB", sz="4")
            for idx_pl, linea_fp in enumerate(pie_lineas):
                if idx_pl > 0:
                    p_fp = sec0.first_page_footer.add_paragraph()
                    p_fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p_fp.paragraph_format.line_spacing = 1.15
                    p_fp.paragraph_format.space_before = Pt(0)
                    p_fp.paragraph_format.space_after = Pt(0)
                r_fp = p_fp.add_run(linea_fp)
                r_fp.italic = idx_pl == len(pie_lineas) - 1
                bloques.fijar_fuente_run(r_fp, t.fuente)
                r_fp.font.size = Pt(8.0)
                r_fp.font.color.rgb = t.rgb_secundario()

        bloques.aplicar_metadatos(
            doc,
            titulo=titulo,
            autor=", ".join(lista_integrantes),
            asunto=subtitulo or inst_final,
        )
        return doc

    # Alineación universal de portada: "right" (institucional), "center" (clásica/tesis) o "left" (corporativa/RFC)
    _mapa_alin = {
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
    }
    alin_portada = _mapa_alin.get(str(t.alineacion_portada or "right").lower(), WD_ALIGN_PARAGRAPH.RIGHT)

    # Logo o encabezado visual de portada (prioriza logo_portada; no duplica imagen_encabezado si ya va en first_page_header)
    img_logo = t.resolver_activo(t.logo_portada)
    if img_logo is None and not t.mostrar_encabezado_en_portada:
        img_logo = t.resolver_activo(t.imagen_encabezado)
    # Compactación adaptativa de portada para garantizar 1 sola página en Word y LibreOffice
    # (especialmente con títulos largos, logo circular o listas grupales de 4-6 integrantes).
    n_integrantes_portada = len(lista_integrantes) if es_grupal else 1
    es_portada_densa = (
        len(titulo) > 45
        or n_integrantes_portada >= 3
        or (img_logo is not None and img_logo.exists())
    )
    esp_sup_eff = min(espacio_superior, 26) if es_portada_densa else espacio_superior
    esp_tit_eff = 18 if len(titulo) > 45 else 28
    esp_inf_eff = min(espacio_inferior, 14) if es_portada_densa else espacio_inferior

    p_top = doc.add_paragraph()
    p_top.alignment = alin_portada
    p_top.paragraph_format.line_spacing = 1.15
    p_top.paragraph_format.space_before = Pt(0)
    p_top.paragraph_format.space_after = Pt(esp_sup_eff)
    if img_logo and img_logo.exists():
        p_top.add_run().add_picture(str(img_logo), width=Inches(1.25))

    if subtitulo:
        p_sub = doc.add_paragraph()
        p_sub.alignment = alin_portada
        p_sub.paragraph_format.line_spacing = 1.15
        p_sub.paragraph_format.space_before = Pt(0)
        p_sub.paragraph_format.space_after = Pt(2)
        r_sub = p_sub.add_run(subtitulo.upper())
        bloques.fijar_fuente_run(r_sub, t.fuente)
        r_sub.font.size = Pt(15)
        r_sub.font.color.rgb = t.rgb_secundario()

    p_tit = doc.add_paragraph()
    p_tit.alignment = alin_portada
    p_tit.paragraph_format.line_spacing = 1.18
    p_tit.paragraph_format.space_before = Pt(0)
    p_tit.paragraph_format.space_after = Pt(esp_tit_eff)
    r_tit = p_tit.add_run(titulo)
    r_tit.bold = True
    bloques.fijar_fuente_run(r_tit, t.fuente)
    r_tit.font.size = Pt(24 if len(titulo) > 60 else 26)
    r_tit.font.color.rgb = t.rgb_primario()

    p_lbl = doc.add_paragraph()
    p_lbl.alignment = alin_portada
    p_lbl.paragraph_format.line_spacing = 1.15
    p_lbl.paragraph_format.space_before = Pt(0)
    p_lbl.paragraph_format.space_after = Pt(4)
    if es_grupal:
        etiqueta_autor = f"{(grupo or 'GRUPO DE TRABAJO').upper()} — INTEGRANTES:"
    else:
        etiqueta_autor = "ESTUDIANTE:" if (t.nombre == "apa7" or tarea is not None) else "AUTOR:"

    r_g = p_lbl.add_run(etiqueta_autor)
    r_g.bold = True
    bloques.fijar_fuente_run(r_g, t.fuente)
    r_g.font.size = Pt(10.5)
    r_g.font.color.rgb = t.rgb_texto()

    p_nom = doc.add_paragraph()
    p_nom.alignment = alin_portada
    p_nom.paragraph_format.line_spacing = 1.2
    p_nom.paragraph_format.space_before = Pt(0)
    p_nom.paragraph_format.space_after = Pt(14)
    r_nom = p_nom.add_run("\n".join(lista_integrantes if es_grupal else lista_integrantes[:1]))
    bloques.fijar_fuente_run(r_nom, t.fuente)
    r_nom.font.size = Pt(10)
    r_nom.font.color.rgb = t.rgb_texto()

    per_portada = periodo or f"Periodo {datetime.date.today().year}"
    lineas_pie = [x for x in (doc_final, org_final, inst_final, per_portada) if x]

    img_banner = t.resolver_activo(t.banner_inferior)
    img_pie_activo = t.resolver_activo(t.imagen_pie)
    mostrar_banner_en_cuerpo = bool(
        img_banner
        and img_banner.exists()
        and not (t.mostrar_pie_en_portada and img_pie_activo and img_pie_activo.exists())
    )

    p_pie = doc.add_paragraph()
    p_pie.alignment = alin_portada
    p_pie.paragraph_format.line_spacing = 1.2
    p_pie.paragraph_format.space_before = Pt(0)
    p_pie.paragraph_format.space_after = Pt(16 if mostrar_banner_en_cuerpo else esp_inf_eff)
    r_pie = p_pie.add_run("\n".join(lineas_pie))
    bloques.fijar_fuente_run(r_pie, t.fuente)
    r_pie.font.size = Pt(9.5)
    r_pie.font.color.rgb = t.rgb_secundario()

    if mostrar_banner_en_cuerpo and img_banner is not None:
        p_ban = doc.add_paragraph()
        p_ban.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_ban.paragraph_format.space_before = Pt(12)
        p_ban.paragraph_format.space_after = Pt(0)
        p_ban.add_run().add_picture(str(img_banner), width=Inches(5.8))

    bloques.aplicar_metadatos(
        doc,
        titulo=titulo,
        autor=", ".join(lista_integrantes),
        asunto=subtitulo or inst_final,
    )

    p_brk = doc.add_page_break()
    p_brk.paragraph_format.line_spacing = 1.0
    p_brk.paragraph_format.space_before = Pt(0)
    p_brk.paragraph_format.space_after = Pt(0)
    return doc


def titulo_seccion(
    doc: Any,
    texto: str,
    nivel: int = 1,
    criterios: Optional[Union[str, List[str]]] = None,
    *,
    tema: Optional[TemaRef] = None,
    antes: int = 12,
    despues: int = 4,
) -> Any:
    """Inserta un encabezado Word Heading N con estilo del tema y marcadores XML de rúbrica."""
    t = _tema_de_doc(doc, tema)
    nivel = min(max(int(nivel), 1), 5)
    p = doc.add_paragraph(style=f"Heading {nivel}")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (nivel == 1 and t.h1_centrado) else WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = t.interlineado
    pf.space_before = Pt(0) if t.norma_apa7 else Pt(antes)
    pf.space_after = Pt(0) if t.norma_apa7 else Pt(despues)
    pf.keep_with_next = True
    if t.norma_apa7 and nivel in (4, 5):
        pf.first_line_indent = Inches(0.5)

    texto_limpio = re.sub(r"\*\*\*([^*]+?)\*\*\*", r"\1", str(texto))
    texto_limpio = re.sub(r"\*\*([^*]+?)\*\*", r"\1", texto_limpio)
    texto_limpio = re.sub(r"\*(?!\s)([^*]+?)(?<!\s)\*", r"\1", texto_limpio).strip()
    if t.norma_apa7 and nivel in (4, 5) and texto_limpio and not texto_limpio.endswith((".", "?", "!", ":")):
        texto_limpio += "."

    r = p.add_run(texto_limpio)
    r.bold = True
    bloques.fijar_fuente_run(r, t.fuente)

    if nivel == 1:
        r.font.size = Pt(t.tamano_h1)
        r.font.color.rgb = t.rgb_primario() if t.h1_color_primario else t.rgb_texto()
    elif nivel == 2:
        r.font.size = Pt(t.tamano_h2)
        r.font.color.rgb = t.rgb_texto()
    elif nivel == 3:
        r.font.size = Pt(t.tamano_h3)
        r.font.color.rgb = t.rgb_texto()
        r.italic = True
    elif nivel == 4:
        r.font.size = Pt(t.tamano_cuerpo)
        r.font.color.rgb = t.rgb_texto()
    else:
        r.font.size = Pt(t.tamano_cuerpo)
        r.font.color.rgb = t.rgb_texto()
        r.italic = True

    if criterios:
        for c in normalizar_criterios(criterios):
            marcar_elemento(p, PREFIJO_MARCA + c)
    return p


def marcar_transversal(doc: Any, *criterios: str) -> None:
    """Inyecta marcadores de criterios transversales en el último párrafo del documento."""
    if not doc.paragraphs:
        doc.add_paragraph()
    p = doc.paragraphs[-1]
    for c in normalizar_criterios(list(criterios)):
        marcar_elemento(p, PREFIJO_MARCA + c + SUFIJO_TRANSVERSAL)


def parrafo(doc: Any, texto: str = "", *, tema: Optional[TemaRef] = None, **kwargs: Any) -> Any:
    """Inserta párrafos estructurados heredando tipografía, alineación e interlineado del tema activo."""
    t = _tema_de_doc(doc, tema)
    kwargs.setdefault("fuente", t.fuente)
    kwargs.setdefault("tamano", t.tamano_cuerpo)
    kwargs.setdefault("espaciado", t.interlineado)
    kwargs.setdefault("despues", int(t.espacio_despues))
    kwargs.setdefault("sangria", t.sangria_primera_linea)
    kwargs.setdefault("color", t.rgb_texto())
    if "alineacion" not in kwargs and t.alineacion_cuerpo == "left":
        kwargs["alineacion"] = WD_ALIGN_PARAGRAPH.LEFT
    return bloques.parrafo_estructurado(doc, texto, **kwargs)


def tabla(doc: Any, encabezados: List[str], filas: List[List[Any]], **kwargs: Any) -> Any:
    """Genera una tabla editorial alineada al tema activo (layout fijo + anchos proporcionales)."""
    t = _tema_de_doc(doc)
    kwargs.setdefault("fuente", t.fuente)
    kwargs.setdefault("estilo_defecto", t.estilo_tabla)
    return bloques.tabla_academica(doc, encabezados, filas, **kwargs)


def nuevo_documento_tematico(
    titulo: str,
    subtitulo: str = "",
    *,
    tema: TemaRef = "apa7",
    incluir_indice: bool = False,
    **kwargs: Any,
) -> Any:
    """Crea un Document() inicializado con `apa7` o cualquier archivo `theme.json` personalizado."""
    from docx import Document

    doc = Document()
    aplicar_portada(doc, titulo=titulo, subtitulo=subtitulo, tema=tema, **kwargs)
    if incluir_indice:
        t = _tema_de_doc(doc)
        bloques.insertar_indice_automatico(doc, fuente=t.fuente)
    return doc


def guardar_documento(doc: Any, salida: Union[Path, str]) -> Path:
    """Rellena el índice provisional (si existe), crea carpetas padre y guarda el .docx."""
    bloques.rellenar_indice(doc)
    destino = Path(salida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(destino))
    return destino


class MotorInstitucional:
    """Motor documental configurable por tema JSON (implementa BaseDocumentEngine)."""

    def __init__(self, tema: TemaRef = "apa7") -> None:
        self.tema = temas.cargar_tema(tema)

    def configurar_pagina(self, doc: Any, imagen_header: Optional[Path] = None, **kwargs: Any) -> Any:
        return configurar_pagina(doc, tema=self.tema, imagen_header=imagen_header)

    def titulo_seccion(
        self,
        doc: Any,
        texto: str,
        nivel: int = 1,
        criterios: Optional[Union[str, List[str]]] = None,
        **kwargs: Any,
    ) -> Any:
        return titulo_seccion(doc, texto, nivel=nivel, criterios=criterios, tema=self.tema, **kwargs)

    def marcar_transversal(self, doc: Any, *criterios: str) -> None:
        marcar_transversal(doc, *criterios)


registrar_motor("institucional", MotorInstitucional)

# Re-exportaciones de conveniencia para scripts que importen solo formato_institucional
formula_bloque = omml.formula_bloque
texto_a_omml = omml.texto_a_omml
normalizar_latex_a_unicode = omml.normalizar_latex_a_unicode
dividir_formula_larga = omml.dividir_formula_larga
enunciado_formal = bloques.enunciado_formal
codigo_bloque = bloques.codigo_bloque
caja_captura_evidencia = bloques.caja_captura_evidencia
resumen_ejecutivo = bloques.resumen_ejecutivo
insertar_indice_automatico = bloques.insertar_indice_automatico
rellenar_indice = bloques.rellenar_indice
aplicar_metadatos = bloques.aplicar_metadatos
tabla_academica = bloques.tabla_academica
tabla_institucional = tabla

if __package__ in (None, ""):
    from apa_docx import referencias, salto_de_pagina, vinieta
else:
    from .apa_docx import referencias, salto_de_pagina, vinieta  # noqa: F401

__all__ = [
    "Bibliografia",
    "MotorInstitucional",
    "aplicar_metadatos",
    "aplicar_portada",
    "caja_captura_evidencia",
    "codigo_bloque",
    "configurar_pagina",
    "dividir_formula_larga",
    "enunciado_formal",
    "formula_bloque",
    "guardar_documento",
    "insertar_indice_automatico",
    "marcar_transversal",
    "normalizar_latex_a_unicode",
    "nuevo_documento_tematico",
    "parrafo",
    "referencias",
    "rellenar_indice",
    "resumen_ejecutivo",
    "salto_de_pagina",
    "tabla",
    "tabla_academica",
    "tabla_institucional",
    "texto_a_omml",
    "titulo_seccion",
    "vinieta",
]
