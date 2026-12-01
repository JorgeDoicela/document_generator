# -*- coding: utf-8 -*-
"""Backend Typst científico (DocumentoIR -> .typ + .bib + compilación PDF instantánea).

Genera archivos `.typ` con microtipografía de publicación científica (presets `paper`
estilo Google Research, `ieee` 2 columnas y `apa7`) y compila a PDF en milisegundos
mediante el paquete Python `typst` (`pip install -e ".[typst]"`) o el binario `typst`.
"""
from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple, Union

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from auditoria import ficha as ficha_mod  # type: ignore[import-not-found]
    from nucleo import ir_documento as ir_mod  # type: ignore[import-not-found]
    from nucleo import plataforma  # type: ignore[import-not-found]
    from wordml import omml  # type: ignore[import-not-found]
else:
    from ..auditoria import ficha as ficha_mod
    from ..nucleo import ir_documento as ir_mod
    from ..nucleo import plataforma
    from ..wordml import omml

_RE_INLINE = re.compile(
    r"(`[^`]+`|\*\*\*[^*]+?\*\*\*|\*\*[^*]+?\*\*|\*(?!\s)[^*]+?(?<!\s)\*|\[@!?[A-Za-z_][\w-]*(?:[^]]*)\]|(?<![\w.@])@[A-Za-z_][\w-]*)"
)


@dataclass(frozen=True)
class ResultadoTypst:
    ruta_typ: Path
    ruta_bib: Optional[Path]
    ruta_pdf: Optional[Path] = None
    motor_usado: Optional[str] = None
    error_compilacion: Optional[str] = None


_RE_TYPST_ESPECIALES = re.compile(r"(//|/\*|[\\#$*_<>@`\[\]~])")


def _truncar_titulo_cabecera(titulo: str, max_chars: int = 72) -> str:
    """Acorta un título en límite de palabra para el encabezado corriente sin cortar tokens."""
    txt = titulo.strip()
    if len(txt) <= max_chars:
        return txt
    corte = txt[: max_chars - 1].rsplit(" ", 1)[0].rstrip(" ,;:-([")
    return (corte or txt[: max_chars - 1]) + "..."


def escapar_typst(texto: str) -> str:
    """Escapa caracteres de marcado y comentarios de Typst en prosa en un solo pase."""
    def _reemplazar(m: re.Match[str]) -> str:
        tok = m.group(0)
        if tok == "//":
            return r"\//"
        if tok == "/*":
            return r"\/\*"
        return "\\" + tok

    return _RE_TYPST_ESPECIALES.sub(_reemplazar, texto)


def _latex_math_a_typst(expr: str) -> str:
    """Convierte expresiones matemáticas LaTeX comunes a sintaxis matemática válida de Typst."""
    s = expr.strip()
    # Retirar envoltorios de entornos LaTeX (align, equation, gather) y delimitadores \left/\right
    s = re.sub(r"\\begin\{(?:align|aligned|equation|gather)\*?\}", "", s)
    s = re.sub(r"\\end\{(?:align|aligned|equation|gather)\*?\}", "", s)
    s = re.sub(r"\\(?:left|right)(?=\s*[\(\)\[\]\{\}\|])", "", s)
    s = s.replace(r"\\", " \\ ")
    # En Typst math, el texto literal dentro de \text{...}/\mathrm{...} debe ir entre comillas
    # para que Typst no lo interprete como nombre de variable inexistente.
    s = re.sub(
        r"\\operatorname\s*\{([^{}]*)\}",
        lambda m: f'op("{m.group(1).replace(chr(34), "")}")',
        s,
    )
    s = re.sub(
        r"\\(?:text|textrm|mathrm|textbf|mathit)\s*\{([^{}]*)\}",
        lambda m: f'"{m.group(1).replace(chr(34), "")}"',
        s,
    )
    for _ in range(4):
        nuevo = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
        nuevo = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"sqrt(\1)", nuevo)
        if nuevo == s:
            break
        s = nuevo
    s = omml.normalizar_latex_a_unicode(s)
    # Normalizar subíndices/superíndices con llaves {x} -> (x) para sintaxis math de Typst
    s = re.sub(r"_\{([^{}]+)\}", r"_(\1)", s)
    s = re.sub(r"\^\{([^{}]+)\}", r"^(\1)", s)
    return str(s).strip()


def _formatear_inline_typst(texto: str, claves_validas: set[str]) -> str:
    """Convierte Markdown inline y citas declarativas (`[@clave]`, `@clave`) a Typst."""
    partes = _RE_INLINE.split(texto)
    salida: List[str] = []

    for parte in partes:
        if not parte:
            continue
        if parte.startswith("`") and parte.endswith("`") and len(parte) >= 2:
            salida.append("`" + parte[1:-1].replace("`", "") + "`")
        elif parte.startswith("***") and parte.endswith("***") and len(parte) >= 6:
            salida.append("*_" + escapar_typst(parte[3:-3]) + "_*")
        elif parte.startswith("**") and parte.endswith("**") and len(parte) >= 4:
            salida.append("*" + escapar_typst(parte[2:-2]) + "*")
        elif parte.startswith("*") and parte.endswith("*") and len(parte) >= 2:
            salida.append("_" + escapar_typst(parte[1:-1]) + "_")
        elif parte.startswith("[@") and parte.endswith("]"):
            contenido = parte[1:-1].strip()
            items = [p.strip() for p in contenido.split(";") if p.strip()]
            citas_typ: List[str] = []
            valido = True
            for it in items:
                if it.startswith("@!"):
                    resto = it[2:].strip()
                    cl = resto.split(",", 1)[0].strip()
                    if cl in claves_validas:
                        citas_typ.append(f"#cite(<{cl}>, form: \"prose\")")
                    else:
                        valido = False
                        break
                elif it.startswith("@"):
                    resto = it[1:].strip()
                    if "," in resto:
                        cl, pg = [x.strip() for x in resto.split(",", 1)]
                        if cl in claves_validas:
                            citas_typ.append(f"#cite(<{cl}>, supplement: [{escapar_typst(pg)}])")
                        else:
                            valido = False
                            break
                    elif resto in claves_validas:
                        citas_typ.append(f"@{resto}")
                    else:
                        valido = False
                        break
                else:
                    valido = False
                    break
            salida.append(" ".join(citas_typ) if (valido and citas_typ) else escapar_typst(parte))
        elif parte.startswith("@") and parte[1:] in claves_validas:
            salida.append(f"#cite(<{parte[1:]}>, form: \"prose\")")
        else:
            salida.append(escapar_typst(parte))
    return "".join(salida)


def renderizar_typst(
    doc_ir: ir_mod.DocumentoIR,
    *,
    tema: Optional[str] = None,
    estilo_citas: Optional[str] = None,
    nombre_bib: str = "referencias.bib",
    tarea: Optional[Union[Path, str]] = None,
) -> Tuple[str, str]:
    """Renderiza un `DocumentoIR` a `(codigo_typ, contenido_bib)`."""
    meta = doc_ir.meta
    tema_key = str(tema or meta.get("tema") or meta.get("formato") or "paper").strip().lower()
    if tema_key in ("arxiv", "preprint"):
        tema_key = "paper"
    es_dos_col = tema_key in ("ieee", "dos-columnas", "twocolumn")
    es_apa = tema_key in ("apa", "apa7")

    estilo_c = str(estilo_citas or meta.get("estilo_citas") or meta.get("citas") or ("ieee" if es_dos_col else "apa7")).strip().lower()
    csl_style = {"apa": "apa", "apa7": "apa", "ieee": "ieee", "vancouver": "vancouver"}.get(estilo_c, "apa")

    claves_validas = {r.clave for r in doc_ir.referencias}
    titulo_str = doc_ir.titulo
    titulo_esc = escapar_typst(titulo_str)
    ed = ficha_mod.resolver_metadatos_ir(meta, tarea=tarea, ruta_origen=doc_ir.ruta_origen)
    institucion = ed.institucion
    carrera = ed.carrera
    docente = ed.docente
    subtitulo = ed.subtitulo
    fecha = ed.fecha
    resumen = str(meta.get("resumen") or "").strip()
    palabras_clave = ir_mod.normalizar_lista_str(meta.get("palabras_clave"))
    enlaces = ir_mod.normalizar_lista_str(meta.get("enlaces"))
    contacto = str(meta.get("contacto") or "").strip()

    titulo_hdr_esc = escapar_typst(_truncar_titulo_cabecera(titulo_str, max_chars=72))

    if es_apa:
        page_setup = [
            '#set page(paper: "us-letter", margin: 1in, numbering: "1", number-align: top + right)',
            '#set text(font: ("Times New Roman", "Liberation Serif", "New Computer Modern"), size: 12pt, lang: "es")',
            "#set par(justify: true, leading: 1.5em, first-line-indent: 0.5in)",
        ]
    elif es_dos_col:
        page_setup = [
            f'#set page(paper: "a4", margin: (top: 0.8in, bottom: 0.85in, x: 0.7in), columns: 2, numbering: "1", number-align: bottom + center, header: context if counter(page).get().first() > 1 {{ align(center, text(size: 8.5pt, fill: luma(110))[{titulo_hdr_esc}]) }})',
            '#set text(font: ("Georgia", "Liberation Serif", "New Computer Modern"), size: 10pt, lang: "es")',
            "#set par(justify: true, leading: 0.65em)",
        ]
    else:
        # Preset `paper` estilo Google Research / DeepMind (2609.14858v2.pdf)
        pie_p1_partes = []
        if contacto:
            pie_p1_partes.append(f"Correspondencia: {escapar_typst(contacto)}")
        inst_per = " · ".join(escapar_typst(x) for x in (institucion, fecha) if x)
        if inst_per:
            pie_p1_partes.append(f"_{inst_per}_")
        pie_p1_typ = " \\ ".join(pie_p1_partes)
        footer_expr = (
            f'context if counter(page).get().first() == 1 {{ line(length: 100%, stroke: 0.4pt + luma(200)); v(2pt); text(size: 8pt, fill: luma(110))[{pie_p1_typ}] }} else {{ align(center, text(size: 9pt, fill: luma(90))[#counter(page).display()]) }}'
            if pie_p1_typ
            else 'context if counter(page).get().first() > 1 { align(center, text(size: 9pt, fill: luma(90))[#counter(page).display()]) }'
        )
        page_setup = [
            f'#set page(paper: "a4", margin: (top: 0.95in, bottom: 0.85in, x: 0.87in), header: context if counter(page).get().first() > 1 {{ align(center, text(size: 8.5pt, fill: luma(110))[{titulo_hdr_esc}]); line(length: 100%, stroke: 0.4pt + luma(210)) }}, footer: {footer_expr})',
            '#set text(font: ("Georgia", "Liberation Serif", "New Computer Modern"), size: 11pt, lang: "es", fill: rgb("#111827"))',
            "#set par(justify: true, leading: 0.72em)",
            "#show heading.where(level: 1): set text(size: 13pt, weight: \"bold\")",
            "#show heading.where(level: 2): set text(size: 11.5pt, weight: \"bold\")",
            "#show heading.where(level: 3): set text(size: 10.5pt, weight: \"bold\", style: \"italic\")",
        ]

    lineas: List[str] = [
        f'#set document(title: "{titulo_str.replace(chr(34), "")}")',
        *page_setup,
        "",
    ]

    # Cabecera / Portada
    if es_apa:
        lineas.extend([
            "#v(4em)",
            f"#align(center)[*{titulo_esc}*]",
            "#v(1em)",
            *(f"#align(center)[{escapar_typst(linea)}]" for linea in ed.lineas_portada_autoria),
            *(
                [f"#align(center)[{escapar_typst(', '.join(x for x in (carrera, institucion) if x))}]"]
                if (carrera or institucion)
                else []
            ),
            *( [f"#align(center)[{escapar_typst(subtitulo)}]"] if subtitulo else [] ),
            *( [f"#align(center)[{escapar_typst(docente)}]"] if docente else [] ),
            *( [f"#align(center)[{escapar_typst(fecha)}]"] if fecha else [] ),
            "#pagebreak()",
        ])
        if resumen:
            lineas.extend([
                "#align(center)[*Resumen*]",
                "#par(first-line-indent: 0pt)[" + _formatear_inline_typst(resumen, claves_validas) + "]",
                *(
                    [f"_Palabras clave:_ {escapar_typst(', '.join(palabras_clave))}"]
                    if palabras_clave
                    else []
                ),
                "#pagebreak()",
            ])
    else:
        meta_linea = " · ".join(escapar_typst(x) for x in (institucion, carrera, subtitulo, fecha) if x)
        cabecera_items = [
            f"#text(size: 19pt, weight: \"bold\")[{titulo_esc}]",
            "#v(0.4em)",
            f"#text(size: 9.5pt, weight: \"bold\")[{escapar_typst(ed.linea_autores)}]",
        ]
        if meta_linea:
            cabecera_items.append(f"#v(0.15em)\n#text(size: 8.5pt, fill: luma(105))[{meta_linea}]")
        if resumen:
            cabecera_items.append(
                "#v(0.7em)\n#text(size: 10pt)[" + _formatear_inline_typst(resumen, claves_validas) + "]"
            )
        if palabras_clave:
            cabecera_items.append(
                f"#v(0.3em)\n#text(size: 9pt, fill: luma(105))[*_Palabras clave:_* {escapar_typst(', '.join(palabras_clave))}]"
            )
        if enlaces:
            cabecera_items.append(
                f"#v(0.3em)\n#text(size: 8.5pt, fill: luma(105), font: \"Courier New\")[{escapar_typst('  |  '.join(enlaces))}]"
            )
        cabecera_items.append("#v(0.4em)\n#line(length: 100%, stroke: 0.6pt + luma(205))\n#v(0.6em)")

        if es_dos_col:
            lineas.append("#place(top + center, scope: \"parent\", float: true)[\n" + "\n".join(cabecera_items) + "\n]")
        else:
            lineas.extend(cabecera_items)

    # Bloques del cuerpo
    for nodo in doc_ir.bloques:
        if isinstance(nodo, ir_mod.SaltoPaginaIR):
            lineas.append("#pagebreak()")
        elif isinstance(nodo, ir_mod.EncabezadoIR):
            pref = "=" * min(max(nodo.nivel, 1), 5)
            crit_com = f" // criterios: {', '.join(nodo.criterios)}" if nodo.criterios else ""
            lineas.append(f"\n{pref} {escapar_typst(nodo.texto)}{crit_com}\n")
        elif isinstance(nodo, ir_mod.ParrafoIR):
            lineas.append(_formatear_inline_typst(nodo.texto, claves_validas) + "\n")
        elif isinstance(nodo, ir_mod.CitaBloqueIR):
            lineas.append(
                f'#pad(left: 0.25in)[*{escapar_typst(nodo.etiqueta)}:* _{_formatear_inline_typst(nodo.texto, claves_validas)}_]\n'
            )
        elif isinstance(nodo, ir_mod.CodigoIR):
            lang = nodo.lenguaje.strip()
            max_ticks = max((len(m.group(0)) for m in re.finditer(r"`+", nodo.codigo)), default=0)
            valla = "`" * max(3, max_ticks + 1)
            lineas.append(f"{valla}{lang}\n{nodo.codigo}\n{valla}\n")
        elif isinstance(nodo, ir_mod.EcuacionIR):
            eq_typ = _latex_math_a_typst(nodo.expresion)
            max_eq = 48 if es_dos_col else 82
            if len(eq_typ) > max_eq and " \\ " not in eq_typ:
                partes_eq = omml.dividir_formula_larga(eq_typ, max_long=max_eq)
                if len(partes_eq) > 1:
                    eq_typ = " \\ ".join(partes_eq)
            if es_dos_col:
                lineas.append(f"#text(size: 8.5pt)[$ {eq_typ} $]\n")
            else:
                lineas.append(f"$ {eq_typ} $\n")
            if nodo.leyenda:
                lineas.append(f"#align(center)[#text(size: 8.5pt, fill: luma(110))[_{escapar_typst(nodo.leyenda)}_]]\n")
        elif isinstance(nodo, ir_mod.TablaIR):
            ncols = len(nodo.encabezados)
            celdas_hdr = ", ".join(
                f"[*{_formatear_inline_typst(h, claves_validas)}*]" for h in nodo.encabezados
            )
            filas_typ = [
                "  " + ", ".join(f"[{_formatear_inline_typst(c, claves_validas)}]" for c in fila) + ","
                for fila in nodo.filas
            ]
            inset_tbl = "4pt" if ncols >= 4 else "6pt"
            tbl_lineas = [
                f"#table(columns: {ncols}, stroke: none, inset: {inset_tbl},",
                "  table.hline(stroke: 1pt),",
                f"  table.header({celdas_hdr}),",
                "  table.hline(stroke: 0.6pt),",
                *filas_typ,
                "  table.hline(stroke: 1pt),",
                ")",
            ]
            tbl_bloque = "\n".join(tbl_lineas)
            if es_dos_col and ncols >= 4:
                lineas.append(
                    '#place(top + center, scope: "parent", float: true)[\n'
                    "  #set text(size: 8pt)\n"
                    f"  {tbl_bloque}\n"
                    "]\n"
                )
            elif ncols >= 4:
                lineas.append(f"#block(width: 100%)[\n  #set text(size: 8.5pt)\n  {tbl_bloque}\n]\n")
            else:
                lineas.append(tbl_bloque + "\n")
        elif isinstance(nodo, ir_mod.FiguraIR):
            pie_t = _formatear_inline_typst(nodo.pie or nodo.alt, claves_validas)
            ruta_typ = nodo.ruta.replace("\\", "/").replace('"', '\\"')
            lineas.append(
                f'#figure(image("{ruta_typ}", width: 88%), caption: [{pie_t}])\n'
            )
        elif isinstance(nodo, ir_mod.ListaItemIR):
            pref_l = "+" if nodo.ordenado else "-"
            lineas.append(f"{pref_l} {_formatear_inline_typst(nodo.texto, claves_validas)}")

    contenido_bib = ir_mod.generar_bibtex(doc_ir.referencias)
    if doc_ir.referencias:
        lineas.append(f'\n#bibliography("{nombre_bib}", title: "Referencias", style: "{csl_style}")\n')

    return "\n".join(lineas) + "\n", contenido_bib


def compilar_pdf_typst(ruta_typ: Path, *, timeout: int = 60) -> Tuple[Optional[Path], Optional[str], Optional[str]]:
    """Compila un `.typ` a `.pdf` usando el paquete Python `typst` o el binario `typst`."""
    hallado = plataforma.buscar_typst()
    if hallado is None:
        guia = plataforma.instrucciones_instalacion_motor("typst")
        return None, None, f"Typst no está instalado (instala con: {guia})."

    ruta_typ = Path(ruta_typ).resolve()
    pdf = ruta_typ.with_suffix(".pdf")

    if hallado == "python:typst":
        try:
            import typst  # type: ignore[import-not-found]

            typst.compile(str(ruta_typ), output=str(pdf))
            if pdf.is_file():
                return pdf, "python:typst", None
            return None, "python:typst", "typst.compile no generó el archivo PDF."
        except Exception as exc:
            return None, "python:typst", str(exc)

    try:
        r = subprocess.run(
            [hallado, "compile", str(ruta_typ), str(pdf)],
            cwd=ruta_typ.parent,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=plataforma.entorno_utf8(),
        )
    except subprocess.TimeoutExpired:
        return None, hallado, f"Compilación Typst excedió el timeout de {timeout} s."

    if r.returncode == 0 and pdf.is_file():
        return pdf, hallado, None
    return None, hallado, (r.stderr or r.stdout or "").strip()[-400:]


def compilar_ir_a_typst(
    doc_ir: ir_mod.DocumentoIR,
    *,
    salida: Optional[Union[str, Path]] = None,
    tema: Optional[str] = None,
    estilo_citas: Optional[str] = None,
    compilar_pdf: bool = True,
    tarea: Optional[Union[Path, str]] = None,
) -> ResultadoTypst:
    """Exporta `DocumentoIR` a `.typ` (+ `.bib`) y opcionalmente compila a `.pdf`."""
    if salida is not None:
        ruta_typ = Path(salida).resolve()
        if ruta_typ.suffix.lower() != ".typ":
            ruta_typ = ruta_typ.with_suffix(".typ")
    elif doc_ir.ruta_origen is not None:
        ruta_typ = doc_ir.ruta_origen.with_suffix(".typ")
    else:
        ruta_typ = (Path.cwd() / "documento.typ").resolve()

    ruta_typ.parent.mkdir(parents=True, exist_ok=True)
    nombre_bib = f"{ruta_typ.stem}_referencias.bib"
    codigo_typ, contenido_bib = renderizar_typst(
        doc_ir, tema=tema, estilo_citas=estilo_citas, nombre_bib=nombre_bib, tarea=tarea
    )
    ruta_typ.write_text(codigo_typ, encoding="utf-8")

    ruta_bib: Optional[Path] = None
    if contenido_bib.strip():
        ruta_bib = ruta_typ.parent / nombre_bib
        ruta_bib.write_text(contenido_bib, encoding="utf-8")

    if not compilar_pdf:
        return ResultadoTypst(ruta_typ=ruta_typ, ruta_bib=ruta_bib)

    pdf, motor, err = compilar_pdf_typst(ruta_typ)
    return ResultadoTypst(
        ruta_typ=ruta_typ,
        ruta_bib=ruta_bib,
        ruta_pdf=pdf,
        motor_usado=motor,
        error_compilacion=err,
    )
