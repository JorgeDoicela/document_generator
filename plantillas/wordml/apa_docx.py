# -*- coding: utf-8 -*-
"""
Plantilla reutilizable para generar informes .docx en normas APA 7 (trabajo
de estudiante). El texto es monocromático; las figuras conservan su color
original, porque en una captura el color suele ser información.

Los datos del estudiante (portada y sufijo de archivos) se leen del .env de
la raíz del repositorio la primera vez que se necesitan, no al importar.

Uso típico en el script de una actividad (lo genera `tareas.py tarea`):

    import sys
    from pathlib import Path
    AQUI = Path(__file__).resolve().parent
    sys.path.insert(0, str(AQUI.parents[2] / "plantillas"))  # materias/<materia>/<tarea>/
    from apa_docx import *

    SALIDA = AQUI / nombre_entregable("A15_Titulo_Corto")   # + sufijo del .env
    bib = Bibliografia()
    bib.agregar("oracle2024", ["Oracle"], 2024, "MySQL 8.4 reference manual",
                url="https://dev.mysql.com/doc/refman/8.4/en/")

    doc, figura, tabla = nuevo_documento(
        titulo="Título del Informe",
        materia="Nombre de la Materia",
        salida=SALIDA,
        tarea=AQUI,           # docente y fecha de entrega desde TAREA.md
    )

    parrafo(doc, "Introducción, sin encabezado como pide APA 7...")
    titulo(doc, "Procedimientos almacenados", 1, criterios="C1")
    parrafo(doc, f"Texto con cita {bib.cita('oracle2024')}.")
    figura(doc, None, "Descripción de la figura", "fig1.png", "Nota explicativa.")
    tabla(doc, None, "Descripción de la tabla", ["Col A", "Col B"], [("x", "y")])
    transversal(doc, "C5")    # p. ej. "Ortografía y redacción"
    referencias(doc, bib)

    guardar_documento(doc, SALIDA)

Ver documentación técnica completa en docs/02-motores-documentales/01-motor-apa7.md.
"""
import datetime
import os
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, List, Optional, Union

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from nucleo import config  # type: ignore[import-not-found]
    from nucleo.bibliografia import (  # type: ignore[import-not-found]
        ESTILOS_CITACION,  # noqa: F401
        Bibliografia,
    )
    from nucleo.bibliografia import clave_alfabetica as _clave_alfabetica  # type: ignore[import-not-found]
    from nucleo.motor_base import (  # type: ignore[import-not-found]
        PREFIJO_MARCA,
        SUFIJO_TRANSVERSAL,
        marcar_elemento,
        normalizar_criterios,
        registrar_motor,
    )
    from wordml import openxml_utils as _oxml  # type: ignore[import-not-found]
else:
    from ..nucleo import config
    from ..nucleo.bibliografia import (
        ESTILOS_CITACION,  # noqa: F401
        Bibliografia,
    )
    from ..nucleo.bibliografia import clave_alfabetica as _clave_alfabetica
    from ..nucleo.motor_base import (
        PREFIJO_MARCA,
        SUFIJO_TRANSVERSAL,
        marcar_elemento,
        normalizar_criterios,
        registrar_motor,
    )
    from . import openxml_utils as _oxml


# Constantes públicas leídas dinámicamente mediante __getattr__
if TYPE_CHECKING:
    NOMBRE_ESTUDIANTE: str
    INSTITUCION: str
    CARRERA: str
    SUFIJO_ARCHIVOS: str

__all__ = [
    "Bibliografia", "NEGRO", "WD_ALIGN_PARAGRAPH",
    "NOMBRE_ESTUDIANTE", "INSTITUCION", "CARRERA", "SUFIJO_ARCHIVOS",
    "apendice", "aplicar_metadatos", "caja_captura_evidencia", "cita_bloque",
    "codigo", "codigo_bloque",
    "convertir_a_grises", "dividir_formula_larga", "enunciado_formal",
    "fecha_hoy", "fecha_portada", "formula_bloque", "guardar_documento",
    "insertar_indice_automatico", "leer_fuente", "nombre_entregable",
    "normalizar_latex_a_unicode", "nuevo_documento", "nuevo_documento_tematico",
    "parrafo", "referencia", "referencias", "resumen_apa", "resumen_ejecutivo",
    "salto_de_pagina", "tabla", "tabla_academica", "tabla_institucional",
    "texto_a_omml", "titulo", "transversal", "vinieta",
]


NEGRO = RGBColor(0, 0, 0)
FUENTE = "Times New Roman"
IDIOMA = "es-ES"

_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
          "agosto", "septiembre", "octubre", "noviembre", "diciembre")

# --------------------------------------------------------------------------
# Datos del estudiante: se leen del .env al primer uso
# --------------------------------------------------------------------------
_CONSTANTES_ENV = ("NOMBRE_ESTUDIANTE", "INSTITUCION", "CARRERA", "SUFIJO_ARCHIVOS")
_config: dict[str, str] | None = None


def _cfg() -> dict[str, str]:
    global _config
    if _config is None:
        _config = dict(config.cargar_o_salir())
    return _config



def __getattr__(nombre):
    # NOMBRE_ESTUDIANTE, INSTITUCION... siguen disponibles como antes, pero
    # solo leen el .env cuando alguien los usa.
    if nombre in _CONSTANTES_ENV:
        return _cfg()[nombre]
    raise AttributeError(f"module {__name__!r} has no attribute {nombre!r}")


def fecha_portada(fecha: datetime.date | None = None) -> str:
    """date(2026, 9, 23) → '23 de septiembre de 2026' (hoy si no se indica)."""
    fecha = fecha or datetime.date.today()
    return f"{fecha.day} de {_MESES[fecha.month - 1]} de {fecha.year}"


def fecha_hoy() -> str:
    return fecha_portada()


def nombre_entregable(
    base,
    extension=".docx",
    *,
    tarea=None,
    grupo=None,
    sufijo=None,
    modalidad=None,
    integrantes=None,
):
    """Genera el nombre estándar del archivo entregable.

    - Modalidad Individual: '<base>_<SUFIJO_ARCHIVOS>.<ext>' (o '<Apellido>_<Nombre>' si cambia el autor).
    - Modalidad Grupal: '<base>_<GRUPO>.<ext>' o sufijo explícito.
    """
    ext = extension if extension.startswith(".") else f".{extension}"
    cfg_actual = _cfg()
    suf = sufijo or cfg_actual["SUFIJO_ARCHIVOS"]

    if __package__ in (None, "") or "." not in __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from auditoria import ficha  # type: ignore[import-not-found]
    else:
        from ..auditoria import ficha

    t_obj = ficha.leer_tarea_opcional(tarea)

    mod_resuelto = modalidad if modalidad is not None else (t_obj.modalidad if t_obj is not None else None)
    grupo_str = str(grupo).strip() if grupo is not None else ""
    if grupo_str:
        grupo_resuelto: str | None = grupo_str
        grupo_excl = ficha.es_grupo_excluido(grupo_str)
    elif t_obj is not None:
        grupo_resuelto = t_obj.grupo
        grupo_excl = t_obj.grupo_excluido
    else:
        grupo_resuelto = None
        grupo_excl = False

    if integrantes is not None:
        integ_resuelto = integrantes
    elif t_obj is not None and t_obj.integrantes:
        integ_resuelto = t_obj.integrantes
    else:
        integ_resuelto = None

    # Si se pasó un grupo explícito no excluido sin forzar modalidad individual, cuenta como grupal
    if modalidad is None and grupo_str and not grupo_excl:
        mod_resuelto = "grupal"

    es_grupal, grupo_final, autores_final = ficha.normalizar_autoria(
        modalidad=str(mod_resuelto) if mod_resuelto is not None else None,
        grupo=grupo_resuelto,
        integrantes=integ_resuelto,
        cfg=cfg_actual,
        defecto_autor="",
        grupo_excluido=grupo_excl,
    )

    if es_grupal:
        suf = grupo_final or suf
    elif not sufijo and autores_final and autores_final[0]:
        import unicodedata
        nom_env = cfg_actual.get("NOMBRE_ESTUDIANTE", "").strip().lower()
        nom_est = autores_final[0].strip()
        if not nom_env or nom_est.lower() != nom_env:
            sin_tildes = unicodedata.normalize("NFKD", nom_est).encode("ascii", "ignore").decode()
            palabras = re.findall(r"[A-Za-z0-9]+", sin_tildes)
            if len(palabras) >= 2:
                suf = f"{palabras[1]}_{palabras[0]}"
            elif palabras:
                suf = palabras[0]

    suf_limpio = re.sub(r"[^\w\-]", "_", str(suf)).strip("_")
    return f"{base}_{suf_limpio}{ext}"


# --------------------------------------------------------------------------
# Utilidades de bajo nivel
# --------------------------------------------------------------------------
def _fuente_fija(rpr, nombre=FUENTE):
    """Fija la fuente en todos los alfabetos y quita las fuentes de tema."""
    _oxml.fijar_fuente_rpr(rpr, nombre)


def _idioma(rpr, idioma=IDIOMA):
    _oxml.configurar_idioma_rpr(rpr, idioma)


def _tema_activo(doc):
    """Devuelve el TemaDocumental asociado al documento si usa un tema no-APA7."""
    meta = getattr(doc, "_rubric_driven", None)
    if isinstance(meta, dict):
        return meta.get("tema")
    return None


def _configurar_doc_defaults(doc, f_nombre: str, tam_cuerpo: float) -> None:
    """Fija w:docDefaults (rFonts, sz y lang) para evitar herencia residual de Calibri en Word/LibreOffice."""
    _oxml.configurar_doc_defaults(doc, f_nombre, tam_cuerpo, idioma=IDIOMA)


def _estilos(doc, tema=None):
    """Normal, docDefaults, encabezados APA 7 niveles 1-5 y viñetas. Soporta APA 7 y cualquier TemaDocumental."""
    if tema is not None:
        f_nombre = tema.fuente
        tam_cuerpo = tema.tamano_cuerpo
        interlineado = tema.interlineado
        espacio_despues = tema.espacio_despues
        color_h1 = tema.rgb_primario() if tema.h1_color_primario else tema.rgb_texto()
        color_txt = tema.rgb_texto()
        h1_centrado = tema.h1_centrado
        es_apa7_estricto = bool(tema.norma_apa7)
        tams_h = {
            1: tema.tamano_h1,
            2: tema.tamano_h2,
            3: tema.tamano_h3,
            4: tema.tamano_cuerpo,
            5: tema.tamano_cuerpo,
        }
    else:
        f_nombre = FUENTE
        tam_cuerpo = 12.0
        interlineado = 2.0
        espacio_despues = 0.0
        color_h1 = NEGRO
        color_txt = NEGRO
        h1_centrado = True
        es_apa7_estricto = True
        tams_h = {1: 12.0, 2: 12.0, 3: 12.0, 4: 12.0, 5: 12.0}

    _configurar_doc_defaults(doc, f_nombre, tam_cuerpo)

    normal = doc.styles["Normal"]
    normal.font.name = f_nombre
    normal.font.size = Pt(tam_cuerpo)
    normal.font.color.rgb = color_txt
    _fuente_fija(normal.element.get_or_add_rPr(), f_nombre)
    _idioma(normal.element.get_or_add_rPr())
    normal.paragraph_format.line_spacing = interlineado
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(espacio_despues)
    normal.paragraph_format.widow_control = True

    for nivel in (1, 2, 3, 4, 5):
        est = doc.styles[f"Heading {nivel}"]
        est.font.name = f_nombre
        est.font.size = Pt(tams_h[nivel])
        est.font.bold = True
        est.font.italic = nivel in (3, 5)
        est.font.color.rgb = color_h1 if nivel == 1 else color_txt
        _fuente_fija(est.element.get_or_add_rPr(), f_nombre)
        pf = est.paragraph_format
        pf.alignment = WD_ALIGN_PARAGRAPH.CENTER if (nivel == 1 and h1_centrado) else WD_ALIGN_PARAGRAPH.LEFT
        pf.line_spacing = interlineado
        pf.space_before = Pt(0) if es_apa7_estricto else Pt(12 if nivel == 1 else 10)
        pf.space_after = Pt(0) if es_apa7_estricto else Pt(4)
        pf.keep_with_next = True
        pf.widow_control = True
        pf.first_line_indent = Inches(0.5) if nivel in (4, 5) else Inches(0)

    viñetas = doc.styles["List Bullet"]
    viñetas.font.name = f_nombre
    viñetas.font.size = Pt(tam_cuerpo)
    viñetas.font.color.rgb = color_txt
    _fuente_fija(viñetas.element.get_or_add_rPr(), f_nombre)
    viñetas.paragraph_format.line_spacing = interlineado
    viñetas.paragraph_format.space_before = Pt(0)
    viñetas.paragraph_format.space_after = Pt(espacio_despues)
    viñetas.paragraph_format.widow_control = True


def _numero_de_pagina(section):
    p = section.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    run = _campo(p, "PAGE")
    run.font.name = FUENTE
    run.font.size = Pt(12)
    run.font.color.rgb = NEGRO
    _fuente_fija(run._element.get_or_add_rPr(), FUENTE)


def _campo(parrafo_, instruccion, texto_previo=""):
    return _oxml.agregar_campo_word(parrafo_, instruccion, texto_previo, color=NEGRO)


def _marcar(parrafo_, nombre):
    """Marcador invisible: así el .docx recuerda qué criterio cubre cada sección."""
    marcar_elemento(parrafo_, nombre)


def _ids_criterios(criterios: Optional[Union[str, List[str]]]) -> list[str]:
    return [str(c) for c in normalizar_criterios(criterios)]





def _agregar_texto_enriquecido(parrafo_obj, texto: str, *, f_nombre: str = FUENTE, tamano: float = 12,
                              negrita: bool = False, cursiva: bool = False, color=NEGRO):
    """Delega el renderizado de texto enriquecido al núcleo único en bloques.py."""
    if __package__ in (None, ""):
        import bloques as _bloques
    else:
        from . import bloques as _bloques
    _bloques.agregar_texto_enriquecido(
        parrafo_obj,
        texto,
        fuente=f_nombre,
        tamano=tamano,
        negrita=negrita,
        cursiva=cursiva,
        color=color,
    )


def _siguiente(doc, clave):
    estado = doc.__dict__.setdefault("_rubric_driven", {})
    estado[clave] = estado.get(clave, 0) + 1
    return estado[clave]


# --------------------------------------------------------------------------
# Bloques de contenido
# --------------------------------------------------------------------------
def parrafo(doc, texto="", *, alineacion=None,
            sangria=None, espaciado=None, negrita=False, cursiva=False,
            tamano=None, antes=0, despues=None):
    tema = _tema_activo(doc)
    f_nombre = tema.fuente if tema is not None else FUENTE
    color_txt = tema.rgb_texto() if tema is not None else NEGRO
    sangria_pulg = tema.sangria_pulgadas if tema is not None else 0.5
    if alineacion is None:
        if tema is not None and tema.alineacion_cuerpo == "left":
            alineacion = WD_ALIGN_PARAGRAPH.LEFT
        else:
            alineacion = WD_ALIGN_PARAGRAPH.JUSTIFY
    if sangria is None:
        sangria = tema.sangria_primera_linea if tema is not None else True
    if espaciado is None:
        espaciado = tema.interlineado if tema is not None else 2.0
    if tamano is None:
        tamano = tema.tamano_cuerpo if tema is not None else 12
    if despues is None:
        despues = tema.espacio_despues if tema is not None else 0

    if texto and "\n" in texto:
        parrafos = []
        for linea in texto.split("\n"):
            linea_limpia = linea.strip()
            if not linea_limpia:
                continue
            es_vinieta = bool(re.match(r"^\s*(?:•\s*|[-*]\s+)", linea))
            p_linea = doc.add_paragraph()
            pf = p_linea.paragraph_format
            pf.line_spacing = espaciado
            if es_vinieta:
                p_linea.alignment = WD_ALIGN_PARAGRAPH.LEFT
                pf.left_indent = Inches(sangria_pulg)
                pf.first_line_indent = Inches(-0.2)
                pf.space_before = Pt(1)
                pf.space_after = Pt(2)
            else:
                p_linea.alignment = alineacion
                pf.space_before = Pt(antes)
                pf.space_after = Pt(despues)
                if sangria:
                    pf.first_line_indent = Inches(sangria_pulg)
            _agregar_texto_enriquecido(
                p_linea,
                linea if not es_vinieta else linea.lstrip(),
                f_nombre=f_nombre,
                tamano=tamano,
                negrita=negrita,
                cursiva=cursiva,
                color=color_txt,
            )
            parrafos.append(p_linea)
        return parrafos[-1] if parrafos else doc.add_paragraph()

    p = doc.add_paragraph()
    p.alignment = alineacion
    pf = p.paragraph_format
    pf.line_spacing = espaciado
    pf.space_before = Pt(antes)
    pf.space_after = Pt(despues)
    pf.widow_control = True
    if sangria:
        pf.first_line_indent = Inches(sangria_pulg)
    if texto:
        _agregar_texto_enriquecido(
            p,
            texto,
            f_nombre=f_nombre,
            tamano=tamano,
            negrita=negrita,
            cursiva=cursiva,
            color=color_txt,
        )
    return p


def titulo(doc, texto, nivel=1, criterios=None):
    """Encabezado APA 7 (niveles 1 a 5) con estilo de Word 'Heading N'.

    nivel 1: centrado y negrita (secciones principales).
    nivel 2: alineado a la izquierda, negrita.
    nivel 3: alineado a la izquierda, negrita y cursiva.
    nivel 4: sangría 0.5", negrita, terminado en punto.
    nivel 5: sangría 0.5", negrita y cursiva, terminado en punto.

    criterios: IDs de la rúbrica que cubre esta sección ("C1" o ["C1", "C2"]).
    Se guardan como marcadores invisibles en el .docx y los usa
    `tareas.py comprobar` para verificar la cobertura.
    """
    nivel = min(max(int(nivel), 1), 5)
    # Limpia asteriscos de markdown para encabezados en el DOM y bookmarks
    texto_limpio = re.sub(r"\*\*\*([^*]+?)\*\*\*", r"\1", str(texto))
    texto_limpio = re.sub(r"\*\*([^*]+?)\*\*", r"\1", texto_limpio)
    texto_limpio = re.sub(r"\*([^*]+?)\*", r"\1", texto_limpio).strip()
    if nivel in (4, 5) and texto_limpio and not texto_limpio.endswith((".", "?", "!", ":")):
        texto_limpio += "."
    p = doc.add_paragraph(texto_limpio, style=f"Heading {nivel}")
    for ident in _ids_criterios(criterios):
        _marcar(p, PREFIJO_MARCA + ident)
    return p


def cita_bloque(doc, texto: str, cita: str = ""):
    """Cita textual larga en bloque según APA 7 (Sec. 8.27, >= 40 palabras).

    Aplica sangría izquierda uniforme de 0.5" (1.27 cm) sin comillas envolventes,
    interlineado doble, alineación izquierda y sangría de primera línea adicional
    de 0.5" únicamente en párrafos subsiguientes. Si se pasa `cita` (p. ej.
    `bib.cita("autor2024", "p. 15")`), se ubica al final tras el punto final.
    """
    tema = _tema_activo(doc)
    f_nombre = tema.fuente if tema is not None else FUENTE
    tam = tema.tamano_cuerpo if tema is not None else 12
    color_txt = tema.rgb_texto() if tema is not None else NEGRO
    esp = tema.interlineado if tema is not None else 2.0
    despues = tema.espacio_despues if tema is not None else 0

    bloques_p = [ln.strip() for ln in str(texto).strip().split("\n") if ln.strip()]
    if not bloques_p:
        return doc.add_paragraph()

    if cita:
        ultimo = bloques_p[-1]
        if not ultimo.endswith((".", "?", "!")):
            ultimo += "."
        bloques_p[-1] = f"{ultimo} {cita.strip()}"

    ultimo_p = None
    for idx, parr in enumerate(bloques_p):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = p.paragraph_format
        pf.line_spacing = esp
        pf.space_before = Pt(0)
        pf.space_after = Pt(despues)
        pf.left_indent = Inches(0.5)
        pf.first_line_indent = Inches(0.5) if idx > 0 else Inches(0)
        pf.widow_control = True
        _agregar_texto_enriquecido(p, parr, f_nombre=f_nombre, tamano=tam, color=color_txt)
        ultimo_p = p
    return ultimo_p


def apendice(doc, titulo_apendice: str = "", *, letra: Optional[str] = None, criterios=None, nueva_pagina: bool = True):
    """Inserta una sección Apéndice conforme a APA 7 (Sec. 2.14) en página nueva."""
    if nueva_pagina:
        salto_de_pagina(doc)
    etiqueta = f"Apéndice {str(letra).strip().upper()}" if letra else "Apéndice"
    p_h = titulo(doc, etiqueta, nivel=1, criterios=criterios)
    if titulo_apendice:
        parrafo(doc, titulo_apendice.strip(), alineacion=WD_ALIGN_PARAGRAPH.CENTER, sangria=False, negrita=True)
    return p_h


def resumen_apa(
    doc,
    texto: str,
    palabras_clave=None,
    *,
    titulo_seccion: str = "Resumen",
    salto_despues: bool = True,
):
    """Inserta una página de Resumen/Abstract conforme a APA 7 (Sec. 2.9–2.10).

    - Etiqueta centrada en negrita ('Resumen' o 'Abstract'), Times New Roman 12 pt, doble espacio.
    - Párrafo de resumen sin sangría de primera línea.
    - Línea opcional 'Palabras clave:' en cursiva con sangría de primera línea de 0.5 pulgadas.
    """
    tema = _tema_activo(doc)
    f_nombre = tema.fuente if tema is not None else FUENTE
    tam = tema.tamano_cuerpo if tema is not None else 12
    color_txt = tema.rgb_texto() if tema is not None else NEGRO
    esp = tema.interlineado if tema is not None else 2.0

    p_tit = parrafo(
        doc,
        titulo_seccion,
        alineacion=WD_ALIGN_PARAGRAPH.CENTER,
        sangria=False,
        negrita=True,
    )
    parrafo(doc, str(texto).strip(), sangria=False)

    if palabras_clave:
        if isinstance(palabras_clave, str):
            lista_kw = [k.strip() for k in palabras_clave.split(",") if k.strip()]
        else:
            lista_kw = [str(k).strip() for k in palabras_clave if str(k).strip()]
        if lista_kw:
            p_kw = doc.add_paragraph()
            p_kw.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf = p_kw.paragraph_format
            pf.line_spacing = esp
            pf.space_before = Pt(0)
            pf.space_after = Pt(0)
            pf.first_line_indent = Inches(0.5)
            pf.widow_control = True
            r_lbl = p_kw.add_run("Palabras clave: ")
            r_lbl.italic = True
            _oxml.fijar_fuente_run(r_lbl, f_nombre)
            r_lbl.font.size = Pt(tam)
            r_lbl.font.color.rgb = color_txt
            r_val = p_kw.add_run(", ".join(lista_kw))
            _oxml.fijar_fuente_run(r_val, f_nombre)
            r_val.font.size = Pt(tam)
            r_val.font.color.rgb = color_txt

    if salto_despues:
        salto_de_pagina(doc)
    return p_tit


def transversal(doc, *criterios):
    """Declara criterios que se cumplen en todo el documento (ortografía,
    formato APA...). No tienen sección propia ni cuentan para el reparto de
    extensión."""
    ids = _ids_criterios(list(criterios) if len(criterios) != 1 else criterios[0])
    p = doc.paragraphs[-1]
    for ident in ids:
        _marcar(p, PREFIJO_MARCA + ident + SUFIJO_TRANSVERSAL)


def vinieta(doc, texto):
    tema = _tema_activo(doc)
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = tema.interlineado if tema is not None else 2.0
    pf.space_before = Pt(0)
    pf.space_after = Pt(2 if tema is not None else 0)
    pf.left_indent = Inches(0.4 if tema is not None else 0.5)
    pf.widow_control = True
    f_nombre = tema.fuente if tema is not None else FUENTE
    tam = tema.tamano_cuerpo if tema is not None else 12
    color_txt = tema.rgb_texto() if tema is not None else NEGRO
    _agregar_texto_enriquecido(p, texto, f_nombre=f_nombre, tamano=tam, color=color_txt)
    return p


def codigo(doc, texto, tamano=8.5):
    """Bloque de código/comandos monoespaciado a espacio sencillo."""
    for linea in texto.split("\n"):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.0
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.left_indent = Inches(0.4)
        pf.first_line_indent = Inches(0)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(linea if linea.strip() else " ")
        r.font.name = "Courier New"
        _fuente_fija(r._element.get_or_add_rPr(), "Courier New")
        r.font.size = Pt(tamano)
        r.font.color.rgb = NEGRO


def salto_de_pagina(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def referencia(doc, texto):
    """Entrada de la lista de referencias con sangría francesa.
    Lo que va entre *asteriscos* sale en cursiva (títulos de libros, revistas)."""
    tema = _tema_activo(doc)
    f_nombre = tema.fuente if tema is not None else FUENTE
    tam = tema.tamano_cuerpo if tema is not None else 12
    color_txt = tema.rgb_texto() if tema is not None else NEGRO
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing = tema.interlineado if tema is not None else 2.0
    pf.left_indent = Inches(0.5)
    pf.first_line_indent = Inches(-0.5)
    pf.space_before = Pt(0)
    pf.space_after = Pt(tema.espacio_despues if tema is not None else 0)
    pf.widow_control = True
    _agregar_texto_enriquecido(p, texto, f_nombre=f_nombre, tamano=tam, color=color_txt)
    return p


def _make_figura(carpeta_capturas):
    """Genera la función figura() con la carpeta de capturas ya fijada."""
    def figura(doc, numero, descripcion, archivo, nota, ancho=5.5):
        """numero=None numera automáticamente (Figura 1, 2...)."""
        tema = _tema_activo(doc)
        f_nombre = tema.fuente if tema is not None else FUENTE
        tam = tema.tamano_cuerpo if tema is not None else 12
        color_txt = tema.rgb_texto() if tema is not None else NEGRO
        esp = tema.interlineado if tema is not None else 2.0

        numero = _siguiente(doc, "figura") if numero is None else numero
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = esp
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run("Figura %s" % numero)
        r.bold = True
        r.font.name = f_nombre
        _fuente_fija(r._element.get_or_add_rPr(), f_nombre)
        r.font.size = Pt(tam)
        r.font.color.rgb = color_txt

        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = esp
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        _agregar_texto_enriquecido(
            p, descripcion, f_nombre=f_nombre, tamano=tam, cursiva=True, color=color_txt
        )

        ruta = os.fspath(archivo)
        if not os.path.isabs(ruta):
            ruta = os.path.join(carpeta_capturas, ruta)
        if os.path.exists(ruta):
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(ruta, width=Inches(ancho))
        else:
            parrafo(doc, "[FALTA LA CAPTURA: %s]" % archivo,
                    alineacion=WD_ALIGN_PARAGRAPH.CENTER, sangria=False)

        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = 2.0 if tema is None else esp
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(12)
        p.paragraph_format.widow_control = True
        r = p.add_run("Nota. ")
        r.italic = True
        r.font.name = f_nombre
        _fuente_fija(r._element.get_or_add_rPr(), f_nombre)
        r.font.size = Pt(10)
        r.font.color.rgb = color_txt
        _agregar_texto_enriquecido(p, nota, f_nombre=f_nombre, tamano=10, color=color_txt)
        return numero
    return figura


def tabla(doc, numero, descripcion, encabezados, filas, anchos=None, estilo=None):
    """Tabla en formato APA 7 oficial (Opción 1) o cuadrícula institucional (Opción 4).

    numero=None numera automáticamente.
    Por defecto genera la tabla en formato APA 7 canónico (3 líneas horizontales,
    cero verticales, fondo blanco). Puede alternarse a cuadrícula pasando estilo='grid'
    o mediante la variable de entorno ESTILO_TABLA=grid. Deja un párrafo después, para
    que dos tablas seguidas no se fusionen (LibreOffice se cuelga con eso).
    """
    try:
        from .tablas_docx import EstilosTabla, resolver_estilo_tabla, tabla_estilizada
    except ImportError:
        from wordml.tablas_docx import (  # type: ignore[import-not-found,no-redef]
            EstilosTabla,
            resolver_estilo_tabla,
            tabla_estilizada,
        )

    tema = _tema_activo(doc)
    numero = _siguiente(doc, "tabla") if numero is None else numero
    defecto_tabla = tema.estilo_tabla if tema is not None else EstilosTabla.APA
    fuente_tabla = tema.fuente if tema is not None else FUENTE
    estilo_resuelto = resolver_estilo_tabla(estilo, defecto=defecto_tabla)
    return tabla_estilizada(
        doc,
        encabezados=encabezados,
        filas=filas,
        estilo=estilo_resuelto,
        anchos=anchos,
        numero_tabla=numero,
        titulo_tabla=descripcion,
        fuente=fuente_tabla,
    )


def leer_fuente(ruta):
    with open(ruta, encoding="utf-8") as f:
        return f.read().rstrip()


def convertir_a_grises(carpeta_capturas, patrones=("*.png", "*.jpg", "*.jpeg")):
    """DESACONSEJADA. Convierte a escala de grises las capturas de una carpeta.

    La norma del repositorio es que **las figuras conserven su color
    original**: el texto del documento es monocromático, las imágenes no. En
    una fotografía o una captura el color suele ser información —qué diodo
    está encendido, de qué color es un cable, si una advertencia está en rojo—
    y perderlo empobrece la evidencia sin ganar nada a cambio.

    Esta función se conserva solo para documentos antiguos que ya dependen de
    ella. Reescribe los archivos **en el sitio**, de modo que antes de
    convertir cada imagen guarda una copia intacta en la subcarpeta
    `originales/`, que ningún glob de la plantilla alcanza. Así la conversión
    deja de ser irreversible: basta con volver a copiar desde ahí.
    """
    import glob
    import shutil

    from PIL import Image

    respaldo = os.path.join(carpeta_capturas, "originales")
    os.makedirs(respaldo, exist_ok=True)
    convertidas = []
    for patron in patrones:
        for ruta in glob.glob(os.path.join(carpeta_capturas, patron)):
            copia = os.path.join(respaldo, os.path.basename(ruta))
            if not os.path.exists(copia):
                shutil.copy2(ruta, copia)
            im = Image.open(ruta).convert("L").convert("RGB")
            im.save(ruta, quality=92)
            convertidas.append(ruta)
    return convertidas


# --------------------------------------------------------------------------
# Citas y referencias (APA 7, IEEE y Vancouver — implementadas en bibliografia.py)
# --------------------------------------------------------------------------
def referencias(doc, bib=None, *, criterios=None, nueva_pagina=True, entradas=()):
    """Sección 'Referencias' (APA 7 alfabético o IEEE/Vancouver por orden de aparición).
    Incluye las fuentes de `bib` que se hayan citado; `entradas` añade referencias manuales."""
    p_ref = titulo(doc, "Referencias", 1, criterios=criterios)
    if nueva_pagina:
        # page_break_before evita páginas en blanco fantasma cuando el cuerpo llega al borde inferior
        p_ref.paragraph_format.page_break_before = True
    textos = [bib.entrada(c) for c in bib.ordenadas()] if bib else []
    textos_manuales = list(entradas)
    if bib and bib.es_numerico:
        lista_final = textos + textos_manuales
    else:
        lista_final = sorted(textos + textos_manuales, key=_clave_alfabetica)
    for texto in lista_final:
        referencia(doc, texto)
    if bib and bib.no_citadas():
        print("Aviso: referencias registradas pero nunca citadas (no se incluyen): "
              + ", ".join(bib.no_citadas()))


# --------------------------------------------------------------------------
# Punto de entrada: crea el documento con portada y estilos ya aplicados
# --------------------------------------------------------------------------
def _extraer_tema_de_texto(texto_fmt: str) -> str:
    """Extrae un nombre de tema o ruta JSON desde un campo de formato (TAREA.md o MATERIA.md)."""
    fmt_limpio = (texto_fmt or "").strip()
    if not fmt_limpio:
        return ""
    fmt_lower = fmt_limpio.lower()
    if fmt_lower in ("apa7", "apa", "por defecto", "default"):
        return ""
    if fmt_lower.endswith(".json") and Path(fmt_limpio).is_file():
        return fmt_limpio
    try:
        if __package__ in (None, "") or "." not in __package__:
            from estilos import temas as temas_mod  # type: ignore[import-not-found]
        else:
            from ..estilos import temas as temas_mod
        for nombre_tema in sorted(temas_mod.listar_temas(), key=len, reverse=True):
            if nombre_tema == "apa7":
                continue
            if re.search(rf"\b{re.escape(nombre_tema.lower())}\b", fmt_lower):
                return str(nombre_tema)
        for alias, destino in sorted(temas_mod._ALIAS_PRESETS.items(), key=lambda x: len(x[0]), reverse=True):
            if re.search(rf"\b{re.escape(alias)}\b", fmt_lower):
                return str(destino)
    except (ImportError, OSError, ValueError):
        pass
    return ""


def _resolver_tema_solicitado(formato, fmt_tarea: str, cfg_actual: dict, fmt_materia: str = "") -> str:
    """Resuelve el tema documental por precedencia: argumento > TAREA.md > MATERIA.md > TEMA_DEFECTO (.env)."""
    mod_formato = (str(formato) if formato is not None else "").strip()
    if mod_formato:
        return mod_formato

    for fuente_fmt in (fmt_tarea, fmt_materia):
        if not fuente_fmt:
            continue
        fmt_lower = fuente_fmt.strip().lower()
        if fmt_lower in ("apa7", "apa", "por defecto", "default"):
            return ""
        hallado = _extraer_tema_de_texto(fuente_fmt)
        if hallado:
            return hallado

    tema_env = str(cfg_actual.get("TEMA_DEFECTO", "")).strip()
    if tema_env and tema_env.lower() not in ("apa7", "apa", "por defecto", "default"):
        return tema_env
    return ""


def nuevo_documento(*, titulo, materia, salida, fecha=None, docente=None, tarea=None,
                    carpeta_capturas=None, nombre=None, institucion=None, carrera=None,
                    indice=False, modalidad=None, grupo=None, integrantes=None,
                    formato=None, resumen=None, palabras_clave=None,
                    unidad=None, tipo_actividad=None,
                    encabezado_titulo=None, encabezado_subtitulo=None):
    """Crea el Document(), aplica estilos APA 7 o un TemaDocumental configurable, arma la portada de
    estudiante (con soporte nativo para modalidad individual o grupal) y deja el cursor listo para el cuerpo.

    Portada APA 7 de estudiante: título, autor(es), grupo si aplica, afiliación (carrera,
    institución), curso, docente y fecha de entrega. En formato `paper` (alias `arxiv`/`preprint`),
    genera cabecera directa de artículo científico en la página 1 con resumen y palabras clave opcionales.
      - tarea: carpeta de la tarea; si se indica, `docente`, `fecha`, `modalidad`,
        `grupo` e `integrantes` se toman de TAREA.md y de la materia cuando no se pasan aquí.
      - fecha: str o datetime.date; por defecto la de entrega, o la de hoy.
      - indice: añade un índice automático tras la portada.
      - formato: preset oficial ("apa7", "paper" o alias "arxiv"/"preprint"), nombre de tema
        en themes/ o themes/local/, ruta a un theme.json, o None (auto-detección por TAREA.md o .env).
      - resumen / palabras_clave: resumen y palabras clave opcionales (integrados en cabecera en modo `paper`).
    """
    salida = os.fspath(salida)
    if __package__ in (None, "") or "." not in __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from auditoria import ficha as _ficha_mod  # type: ignore[import-not-found]
    else:
        from ..auditoria import ficha as _ficha_mod

    fmt_tarea = ""
    fmt_materia = ""
    grupo_excluido_tarea = False
    t_obj = _ficha_mod.leer_tarea_opcional(tarea)
    if t_obj is not None:
        docente = docente or t_obj.materia.docente
        fecha = fecha or t_obj.fecha
        if modalidad is None:
            modalidad = t_obj.modalidad
        if grupo is None:
            grupo = t_obj.grupo
            grupo_excluido_tarea = t_obj.grupo_excluido
        if integrantes is None and t_obj.integrantes:
            integrantes = t_obj.integrantes
        fmt_tarea = str(t_obj.formato or "")
        fmt_materia = str(t_obj.materia.formato or "")

    try:
        cfg_actual = _cfg()
    except SystemExit:
        if institucion and (nombre or integrantes):
            cfg_actual = {
                "INSTITUCION": institucion,
                "CARRERA": carrera or "",
                "NOMBRE_ESTUDIANTE": nombre or "",
            }
        else:
            raise

    if fecha is None or isinstance(fecha, datetime.date):
        fecha = fecha_portada(fecha)
    if carpeta_capturas is None:
        carpeta_capturas = os.path.join(os.path.dirname(os.path.abspath(salida)), "capturas")

    institucion = institucion or cfg_actual["INSTITUCION"]
    carrera = carrera or cfg_actual["CARRERA"]

    es_grupal, grupo, lista_integrantes = _ficha_mod.normalizar_autoria(
        modalidad=modalidad,
        grupo=grupo,
        integrantes=integrantes,
        cfg=cfg_actual,
        nombre=nombre,
        defecto_autor="Estudiante",
        grupo_excluido=grupo_excluido_tarea,
    )

    autor_metadata = ", ".join(lista_integrantes) if lista_integrantes else (grupo or "Estudiante")

    es_objeto_tema = hasattr(formato, "fuente") and hasattr(formato, "rgb_primario")
    tema_solicitado = "" if es_objeto_tema else _resolver_tema_solicitado(formato, fmt_tarea, cfg_actual, fmt_materia=fmt_materia)
    usar_tematico = es_objeto_tema or (bool(tema_solicitado) and tema_solicitado.lower() not in ("apa7", "apa", "por defecto", "default"))

    if usar_tematico:
        doc = Document()
        if __package__ in (None, "") or "." not in __package__:
            from estilos import temas as temas_mod  # type: ignore[import-not-found]
            from wordml import bloques as bloques_mod  # type: ignore[import-not-found]
            from wordml import formato_institucional as fmt_inst  # type: ignore[import-not-found]
        else:
            from ..estilos import temas as temas_mod
            from . import bloques as bloques_mod
            from . import formato_institucional as fmt_inst

        tema_obj = temas_mod.cargar_tema(formato if es_objeto_tema else tema_solicitado)
        _estilos(doc, tema=tema_obj)
        fmt_inst.aplicar_portada(
            doc,
            titulo=titulo,
            subtitulo=materia,
            tema=tema_obj,
            organizacion=carrera or "",
            institucion=institucion or "",
            docente=docente,
            periodo=str(fecha) if fecha else f"Periodo {datetime.date.today().year}",
            modalidad="grupal" if es_grupal else "individual",
            grupo=grupo if grupo is not None else ("n/a" if es_grupal else None),
            integrantes=lista_integrantes,
            tarea=None,
            resumen=resumen,
            palabras_clave=palabras_clave,
            unidad=unidad,
            tipo_actividad=tipo_actividad,
            encabezado_titulo=encabezado_titulo,
            encabezado_subtitulo=encabezado_subtitulo,
        )
        props = doc.core_properties
        props.title, props.author, props.subject = titulo, autor_metadata, materia
        props.language = IDIOMA
        doc.__dict__.setdefault("_rubric_driven", {})["tema"] = tema_obj

        if indice:
            bloques_mod.insertar_indice_automatico(doc, fuente=tema_obj.fuente)

        figura_fn = _make_figura(carpeta_capturas)
        return doc, figura_fn, tabla

    doc = Document()
    _estilos(doc)
    props = doc.core_properties
    props.title, props.author, props.subject = titulo, autor_metadata, materia
    props.language = IDIOMA

    sec = doc.sections[0]
    sec.page_width = Inches(8.5)
    sec.page_height = Inches(11.0)
    sec.top_margin = sec.bottom_margin = Inches(1)
    sec.left_margin = sec.right_margin = Inches(1)
    sec.header_distance = Inches(0.5)
    sec.footer_distance = Inches(0.5)
    sec.different_first_page_header_footer = False
    _numero_de_pagina(sec)

    # ------------------------------- PORTADA -------------------------------
    for _ in range(3):
        parrafo(doc, "", sangria=False)
    parrafo(doc, titulo, alineacion=WD_ALIGN_PARAGRAPH.CENTER, sangria=False, negrita=True)
    parrafo(doc, "", sangria=False)
    afiliacion = ", ".join(x for x in (carrera, institucion) if x)

    lineas_autoria = []
    if es_grupal:
        if grupo:
            lineas_autoria.append(grupo)
        lineas_autoria.extend(lista_integrantes)
    else:
        lineas_autoria.append(lista_integrantes[0] if lista_integrantes else "Estudiante")

    bloque_portada = list(lineas_autoria)
    if afiliacion:
        bloque_portada.append(afiliacion)
    for linea in (materia, docente, fecha):
        if linea:
            bloque_portada.append(linea)

    for linea_texto in bloque_portada:
        parrafo(doc, linea_texto, alineacion=WD_ALIGN_PARAGRAPH.CENTER, sangria=False)
    salto_de_pagina(doc)

    if resumen:
        resumen_apa(doc, resumen, palabras_clave=palabras_clave, salto_despues=True)

    if indice:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run("Índice")
        r.bold = True
        r.font.color.rgb = NEGRO
        campo = _campo(doc.add_paragraph(), 'TOC \\o "1-3" \\h \\z \\u',
                       "Actualiza el índice: clic derecho → Actualizar campo (F9).")
        doc.__dict__.setdefault("_rubric_driven", {})["indice"] = campo
        salto_de_pagina(doc)
        _actualizar_campos_al_abrir(doc)

    # El cuerpo empieza con el título en negrita; la introducción va sin
    # encabezado "Introducción", como pide APA 7.
    parrafo(doc, titulo, alineacion=WD_ALIGN_PARAGRAPH.CENTER, sangria=False, negrita=True)

    figura_fn = _make_figura(carpeta_capturas)
    return doc, figura_fn, tabla


def _actualizar_campos_al_abrir(doc):
    ajustes = doc.settings.element
    if ajustes.find(qn("w:updateFields")) is None:
        el = OxmlElement("w:updateFields")
        el.set(qn("w:val"), "true")
        ajustes.append(el)


def _rellenar_indice(doc):
    """Delega el relleno provisional del índice en bloques.rellenar_indice()."""
    rellenar_indice(doc)


def guardar_documento(doc, salida):
    _rellenar_indice(doc)
    salida = os.fspath(salida)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    doc.save(salida)
    print("Documento generado:", salida)


class MotorAPA7:
    """Motor documental bajo el estándar APA 7 (estudiante)."""

    def configurar_pagina(self, doc, **kwargs):
        _estilos(doc)
        sec = doc.sections[0]
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11.0)
        sec.top_margin = sec.bottom_margin = Inches(1)
        sec.left_margin = sec.right_margin = Inches(1)
        sec.header_distance = Inches(0.5)
        sec.footer_distance = Inches(0.5)
        sec.different_first_page_header_footer = False
        _numero_de_pagina(sec)
        return doc


    def titulo_seccion(
        self,
        doc,
        texto: str,
        nivel: int = 1,
        criterios: Optional[Union[str, List[str]]] = None,
        **kwargs,
    ):
        return titulo(doc, texto, nivel=nivel, criterios=criterios)

    def marcar_transversal(self, doc, *criterios: str) -> None:
        transversal(doc, *criterios)


registrar_motor("apa7", MotorAPA7)


# Exportaciones de conveniencia desde los núcleos genéricos (omml, bloques, formato_institucional)
if __package__ in (None, ""):
    from bloques import (
        aplicar_metadatos,
        caja_captura_evidencia,
        codigo_bloque,
        enunciado_formal,
        ficha_usuario,
        insertar_indice_automatico,
        rellenar_indice,
        resumen_ejecutivo,
        tabla_academica,
    )
    from formato_institucional import nuevo_documento_tematico
    from omml import (
        dividir_formula_larga,
        formula_bloque,
        normalizar_latex_a_unicode,
        texto_a_omml,
    )
else:
    from .bloques import (  # noqa: F401
        aplicar_metadatos,
        caja_captura_evidencia,
        codigo_bloque,
        enunciado_formal,
        ficha_usuario,
        insertar_indice_automatico,
        rellenar_indice,
        resumen_ejecutivo,
        tabla_academica,
    )
    from .formato_institucional import nuevo_documento_tematico  # noqa: F401
    from .omml import (  # noqa: F401
        dividir_formula_larga,
        formula_bloque,
        normalizar_latex_a_unicode,
        texto_a_omml,
    )

tabla_institucional = tabla_academica


