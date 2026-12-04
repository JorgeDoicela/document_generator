# -*- coding: utf-8 -*-
"""Compilador declarativo Markdown + YAML frontmatter -> WordML (.docx).

Consume la Representación Intermedia tipada (`plantillas.ir_documento.DocumentoIR`)
para renderizar documentos WordML con soporte completo de:
  - Temas documentales (`apa7`, `paper` o temas personalizados en `theme.json`).
  - Marcadores XML de rúbrica en encabezados (`# Sección {#C1}` o `{criterios="C1, C2"}`).
  - Criterios transversales (`transversales: [C4, C5]`).
  - Ecuaciones matemáticas OMML vectoriales (`$$ ... $$`).
  - Citas declarativas (`[@clave]`, `[@clave, p. 15]`, `[@c1; @c2]`, `@clave`) en
    estilos APA 7, IEEE numérico o Vancouver.
  - Tablas Markdown con layout fijo (`apa` o `grid`), bloques de código, listas,
    enunciados formales (`>`), figuras (`![alt](ruta)`) y saltos de página (`---`).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from estilos import temas as temas_mod  # type: ignore[import-not-found]
    from nucleo import config  # type: ignore[import-not-found]
    from nucleo import ir_documento as ir_mod  # type: ignore[import-not-found]
    from wordml import apa_docx, bloques, omml  # type: ignore[import-not-found]
    from wordml import formato_institucional as fmt_inst  # type: ignore[import-not-found]
else:
    from ..estilos import temas as temas_mod
    from ..nucleo import config
    from ..nucleo import ir_documento as ir_mod
    from . import apa_docx, bloques, omml
    from . import formato_institucional as fmt_inst

# Re-exportación de compatibilidad para tests y consumidores directos
extraer_frontmatter = ir_mod.extraer_frontmatter

_RE_CITA_BRACKET = re.compile(r"\[(@!?[A-Za-z_][\w-]*(?:[^]]*))\]")
_RE_CITA_NARRATIVA_INLINE = re.compile(r"(?<![\w.@])@([A-Za-z_][\w-]*)")
_RE_CODE_SPAN = re.compile(r"(`[^`]+`)")


def _resolver_citas_texto(texto: str, bib: apa_docx.Bibliografia) -> str:
    """Reemplaza citas declarativas `[@clave]`, `[@c1; @c2]` y `@clave` por el formato activo."""
    if not bib._fuentes:
        return texto

    def _reemplazar_segmento(seg: str) -> str:
        def _sub_corchetes(m: re.Match[str]) -> str:
            contenido = m.group(1).strip()
            partes = [p.strip() for p in contenido.split(";") if p.strip()]
            if len(partes) == 1 and partes[0].startswith("@!"):
                resto = partes[0][2:].strip()
                if "," in resto:
                    clave, pag = [x.strip() for x in resto.split(",", 1)]
                    return str(bib.cita_narrativa(clave, pagina=pag)) if clave in bib._fuentes else m.group(0)
                return str(bib.cita_narrativa(resto)) if resto in bib._fuentes else m.group(0)

            claves: List[str] = []
            pagina = ""
            for p in partes:
                if not p.startswith("@"):
                    return m.group(0)
                cuerpo_p = p[1:].strip()
                if "," in cuerpo_p:
                    cl, pag = [x.strip() for x in cuerpo_p.split(",", 1)]
                    claves.append(cl)
                    pagina = pag
                else:
                    claves.append(cuerpo_p)
            if not claves or any(c not in bib._fuentes for c in claves):
                return m.group(0)
            return str(bib.cita(*claves, pagina=pagina))

        seg = _RE_CITA_BRACKET.sub(_sub_corchetes, seg)

        def _sub_narrativa(m: re.Match[str]) -> str:
            clave = m.group(1)
            return str(bib.cita_narrativa(clave)) if clave in bib._fuentes else m.group(0)

        return _RE_CITA_NARRATIVA_INLINE.sub(_sub_narrativa, seg)

    partes = _RE_CODE_SPAN.split(texto)
    return "".join(p if p.startswith("`") and p.endswith("`") else _reemplazar_segmento(p) for p in partes)


def _crear_documento_base(
    meta: Dict[str, Any],
    *,
    ruta_salida: Path,
    tema_nombre: str,
    tarea: Optional[Path],
    carpeta_capturas: Path,
) -> Tuple[Any, temas_mod.TemaDocumental]:
    titulo_doc = str(meta.get("titulo") or ruta_salida.stem.replace("_", " "))
    materia = str(meta.get("materia") or meta.get("subtitulo") or "")
    institucion = meta.get("institucion")
    carrera = meta.get("carrera") or meta.get("organizacion")
    docente = meta.get("docente")
    fecha = meta.get("fecha") or meta.get("periodo")
    modalidad = meta.get("modalidad")
    grupo = meta.get("grupo")
    integrantes = meta.get("integrantes") or meta.get("autor") or meta.get("estudiante")
    incluir_indice = bool(meta.get("indice", False))

    tema_obj = temas_mod.cargar_tema(tema_nombre)

    if tema_obj.nombre == "apa7":
        cfg_env: Dict[str, str] = {}
        if not integrantes or not institucion:
            try:
                cfg_env = dict(config.cargar())
            except config.ConfigError:
                cfg_env = {}

        nombre_apa: Optional[str] = None
        if not integrantes and tarea is None:
            nombre_apa = cfg_env.get("NOMBRE_ESTUDIANTE") or "Autor"
        inst_apa = str(institucion) if institucion else (cfg_env.get("INSTITUCION") or "Institución")
        carrera_apa = str(carrera) if carrera else cfg_env.get("CARRERA", "")

        doc, _, _ = apa_docx.nuevo_documento(
            titulo=titulo_doc,
            materia=materia or "Documento Académico",
            salida=ruta_salida,
            fecha=fecha,
            docente=docente,
            tarea=tarea,
            carpeta_capturas=str(carpeta_capturas),
            nombre=nombre_apa,
            institucion=inst_apa,
            carrera=carrera_apa,
            indice=incluir_indice,
            modalidad=str(modalidad) if modalidad is not None else None,
            grupo=str(grupo) if grupo is not None else None,
            integrantes=integrantes,
            formato="apa7",
        )
        return doc, tema_obj

    resumen_art = str(meta["resumen"]) if (tema_obj.estilo_portada == "articulo" and meta.get("resumen")) else None
    kw_art = meta.get("palabras_clave") if tema_obj.estilo_portada == "articulo" else None
    if isinstance(kw_art, str):
        kw_art = [x.strip() for x in kw_art.split(",") if x.strip()]
    enlaces_art = meta.get("enlaces") if tema_obj.estilo_portada == "articulo" else None
    contacto_art = meta.get("contacto") if tema_obj.estilo_portada == "articulo" else None

    unidad = meta.get("unidad") or meta.get("encabezado_titulo")
    tipo_actividad = meta.get("tipo_actividad") or meta.get("encabezado_subtitulo")

    doc = fmt_inst.nuevo_documento_tematico(
        titulo=titulo_doc,
        subtitulo=materia,
        tema=tema_obj,
        institucion=str(institucion) if institucion else None,
        organizacion=str(carrera) if carrera else None,
        docente=str(docente) if docente else None,
        periodo=str(fecha) if fecha else None,
        modalidad=str(modalidad) if modalidad is not None else None,
        grupo=str(grupo) if grupo is not None else None,
        integrantes=integrantes,
        tarea=tarea,
        resumen=resumen_art,
        palabras_clave=kw_art if isinstance(kw_art, list) else None,
        enlaces=enlaces_art,
        contacto=str(contacto_art) if contacto_art else None,
        unidad=str(unidad) if unidad else None,
        tipo_actividad=str(tipo_actividad) if tipo_actividad else None,
        incluir_indice=incluir_indice,
    )
    return doc, tema_obj


def compilar_ir_a_docx(
    doc_ir: ir_mod.DocumentoIR,
    *,
    salida: Optional[Union[str, Path]] = None,
    tema: Optional[str] = None,
    estilo_citas: Optional[str] = None,
    tarea: Optional[Union[str, Path]] = None,
) -> Path:
    """Compila un `DocumentoIR` a un archivo WordML `.docx` validable."""
    meta = doc_ir.meta
    origen_dir = doc_ir.ruta_origen.parent if doc_ir.ruta_origen is not None else Path.cwd()

    tema_cfg = ""
    if not tema and not meta.get("tema") and not meta.get("formato"):
        try:
            tema_cfg = str(config.cargar().get("TEMA_DEFECTO", "")).strip()
        except config.ConfigError:
            tema_cfg = ""
    tema_final = str(tema or meta.get("tema") or meta.get("formato") or tema_cfg or "apa7").strip()
    estilo_final = str(
        estilo_citas
        or meta.get("estilo_citas")
        or meta.get("citas")
        or "apa7"
    ).strip()

    if salida is not None:
        ruta_salida = Path(salida).resolve()
    elif meta.get("salida"):
        cand_salida = Path(str(meta["salida"]))
        ruta_salida = cand_salida if cand_salida.is_absolute() else (origen_dir / cand_salida).resolve()
    elif doc_ir.ruta_origen is not None:
        ruta_salida = doc_ir.ruta_origen.with_suffix(".docx")
    else:
        ruta_salida = (Path.cwd() / "documento.docx").resolve()

    tarea_path = (
        Path(tarea).resolve()
        if tarea is not None
        else (origen_dir if (origen_dir / "TAREA.md").is_file() else None)
    )
    carpeta_capturas = origen_dir / "capturas"

    bib = doc_ir.construir_bibliografia(estilo_citas=estilo_final)
    doc, tema_obj = _crear_documento_base(
        meta,
        ruta_salida=ruta_salida,
        tema_nombre=tema_final,
        tarea=tarea_path,
        carpeta_capturas=carpeta_capturas,
    )

    if meta.get("resumen") and tema_obj.estilo_portada != "articulo":
        kw = meta.get("palabras_clave") or []
        if isinstance(kw, str):
            kw = [x.strip() for x in kw.split(",") if x.strip()]
        resumen_resuelto = _resolver_citas_texto(str(meta["resumen"]), bib)
        if tema_obj.norma_apa7 or tema_obj.nombre == "apa7":
            apa_docx.resumen_apa(
                doc,
                resumen_resuelto,
                palabras_clave=kw if isinstance(kw, list) else None,
            )
        else:
            bloques.resumen_ejecutivo(
                doc,
                resumen_resuelto,
                palabras_clave=kw if isinstance(kw, list) else None,
                fuente=tema_obj.fuente,
                tamano=max(tema_obj.tamano_cuerpo - 0.5, 9.5),
                color_titulo=tema_obj.rgb_primario(),
            )

    for nodo in doc_ir.bloques:
        if isinstance(nodo, ir_mod.SaltoPaginaIR):
            apa_docx.salto_de_pagina(doc)
        elif isinstance(nodo, ir_mod.CodigoIR):
            bloques.codigo_bloque(
                doc,
                nodo.codigo,
                etiqueta=nodo.lenguaje or None,
                fuente_pie=tema_obj.fuente,
            )
        elif isinstance(nodo, ir_mod.EcuacionIR):
            omml.formula_bloque(doc, nodo.expresion, nodo.leyenda)
        elif isinstance(nodo, ir_mod.EncabezadoIR):
            apa_docx.titulo(doc, nodo.texto, nivel=nodo.nivel, criterios=nodo.criterios or None)
        elif isinstance(nodo, ir_mod.TablaIR):
            encabezados = [_resolver_citas_texto(c, bib) for c in nodo.encabezados]
            filas = [[_resolver_citas_texto(c, bib) for c in fila] for fila in nodo.filas]
            bloques.tabla_academica(
                doc,
                encabezados,
                filas,
                estilo=tema_obj.estilo_tabla,
                fuente=tema_obj.fuente,
                tamano_cuerpo=max(tema_obj.tamano_cuerpo - 1.0, 9.0),
            )
        elif isinstance(nodo, ir_mod.CitaBloqueIR):
            bloques.enunciado_formal(
                doc,
                _resolver_citas_texto(nodo.texto, bib),
                numero="",
                etiqueta=nodo.etiqueta,
                fuente=tema_obj.fuente,
            )
        elif isinstance(nodo, ir_mod.FiguraIR):
            cand_img = Path(nodo.ruta)
            if not cand_img.is_absolute():
                if (origen_dir / cand_img).is_file():
                    cand_img = origen_dir / cand_img
                elif (carpeta_capturas / cand_img).is_file():
                    cand_img = carpeta_capturas / cand_img
            pie = _resolver_citas_texto(nodo.pie or nodo.alt, bib)
            bloques.caja_captura_evidencia(
                doc,
                cand_img,
                f"Figura {nodo.numero}. {pie or f'Evidencia {nodo.numero}'}",
                fuente=tema_obj.fuente,
            )
        elif isinstance(nodo, ir_mod.ListaItemIR):
            txt_item = _resolver_citas_texto(nodo.texto, bib)
            if nodo.ordenado:
                apa_docx.parrafo(doc, f"{nodo.marcador} {txt_item}", sangria=False)
            else:
                apa_docx.vinieta(doc, txt_item)
        elif isinstance(nodo, ir_mod.ParrafoIR):
            apa_docx.parrafo(doc, _resolver_citas_texto(nodo.texto, bib))

    if doc_ir.transversales and doc.paragraphs:
        apa_docx.transversal(doc, *doc_ir.transversales)

    if bib._citadas:
        apa_docx.referencias(doc, bib, criterios=doc_ir.criterios_referencias)

    apa_docx.guardar_documento(doc, ruta_salida)
    return ruta_salida


def compilar_markdown(
    ruta_md: Union[str, Path],
    *,
    salida: Optional[Union[str, Path]] = None,
    tema: Optional[str] = None,
    estilo_citas: Optional[str] = None,
    tarea: Optional[Union[str, Path]] = None,
) -> Path:
    """Compila un archivo Markdown con frontmatter YAML a un `.docx` validable."""
    doc_ir = ir_mod.parsear_archivo_markdown(ruta_md)
    return compilar_ir_a_docx(
        doc_ir,
        salida=salida,
        tema=tema,
        estilo_citas=estilo_citas,
        tarea=tarea,
    )
