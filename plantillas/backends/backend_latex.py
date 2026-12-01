# -*- coding: utf-8 -*-
"""Backend LaTeX científico (DocumentoIR -> .tex + .bib + compilación PDF opcional).

Genera archivos `.tex` y `referencias.bib` limpios, portables y listos para compilar
localmente (`tectonic`, `xelatex`, `pdflatex`) o subir directamente a Overleaf / arXiv.

Preserva el 100% de la sintaxis matemática LaTeX nativa en bloques `$$ ... $$`
(incluyendo `align`, matrices, integrales y teoremas) sin degradación.
"""
from __future__ import annotations

import re
import shutil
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
else:
    from ..auditoria import ficha as ficha_mod
    from ..nucleo import ir_documento as ir_mod
    from ..nucleo import plataforma

_RE_INLINE = re.compile(
    r"(`[^`]+`|\*\*\*[^*]+?\*\*\*|\*\*[^*]+?\*\*|\*(?!\s)[^*]+?(?<!\s)\*|\[@!?[A-Za-z_][\w-]*(?:[^]]*)\]|(?<![\w.@])@[A-Za-z_][\w-]*)"
)


@dataclass(frozen=True)
class ResultadoLatex:
    ruta_tex: Path
    ruta_bib: Optional[Path]
    ruta_pdf: Optional[Path] = None
    compilador_usado: Optional[str] = None
    error_compilacion: Optional[str] = None


_MAPA_LATEX: dict[str, str] = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_RE_LATEX_ESPECIALES = re.compile(r"[\\&%$#_{}~^]")


_RE_PREFIJO_NUM_SECCION = re.compile(r"^\d+(?:\.\d+)*\.?\s+")


def _truncar_titulo_cabecera(titulo: str, max_chars: int = 72) -> str:
    """Acorta un título en límite de palabra para el encabezado corriente sin cortar tokens."""
    txt = titulo.strip()
    if len(txt) <= max_chars:
        return txt
    corte = txt[: max_chars - 1].rsplit(" ", 1)[0].rstrip(" ,;:-([")
    return (corte or txt[: max_chars - 1]) + "..."


def escapar_latex(texto: str) -> str:
    """Escapa caracteres especiales de LaTeX en texto plano en un solo pase."""
    return _RE_LATEX_ESPECIALES.sub(lambda m: _MAPA_LATEX[m.group(0)], texto)


def _formatear_inline_latex(texto: str, claves_validas: set[str], estilo_citas: str) -> str:
    """Convierte Markdown inline y citas declarativas (`[@clave]`, `@clave`) a LaTeX."""
    partes = _RE_INLINE.split(texto)
    salida: List[str] = []
    es_num = estilo_citas in ("ieee", "vancouver")

    for parte in partes:
        if not parte:
            continue
        if parte.startswith("`") and parte.endswith("`") and len(parte) >= 2:
            salida.append(r"\texttt{" + escapar_latex(parte[1:-1]) + "}")
        elif parte.startswith("***") and parte.endswith("***") and len(parte) >= 6:
            salida.append(r"\textbf{\textit{" + escapar_latex(parte[3:-3]) + "}}")
        elif parte.startswith("**") and parte.endswith("**") and len(parte) >= 4:
            salida.append(r"\textbf{" + escapar_latex(parte[2:-2]) + "}")
        elif parte.startswith("*") and parte.endswith("*") and len(parte) >= 2:
            salida.append(r"\textit{" + escapar_latex(parte[1:-1]) + "}")
        elif parte.startswith("[@") and parte.endswith("]"):
            contenido = parte[1:-1].strip()
            items = [p.strip() for p in contenido.split(";") if p.strip()]
            if len(items) == 1 and items[0].startswith("@!"):
                resto = items[0][2:].strip()
                clave, pag = ([x.strip() for x in resto.split(",", 1)] if "," in resto else (resto, ""))
                if clave in claves_validas:
                    cmd = r"\cite" if es_num else r"\citet"
                    salida.append(f"{cmd}[{escapar_latex(pag)}]{{{clave}}}" if pag else f"{cmd}{{{clave}}}")
                else:
                    salida.append(escapar_latex(parte))
            else:
                claves: List[str] = []
                pag_final = ""
                valido = True
                for it in items:
                    if not it.startswith("@"):
                        valido = False
                        break
                    cuerpo = it[1:].strip()
                    if "," in cuerpo:
                        cl, pg = [x.strip() for x in cuerpo.split(",", 1)]
                        claves.append(cl)
                        pag_final = pg
                    else:
                        claves.append(cuerpo)
                if valido and claves and all(c in claves_validas for c in claves):
                    cmd = r"\cite" if es_num else r"\citep"
                    claves_str = ",".join(claves)
                    salida.append(
                        f"{cmd}[{escapar_latex(pag_final)}]{{{claves_str}}}"
                        if pag_final
                        else f"{cmd}{{{claves_str}}}"
                    )
                else:
                    salida.append(escapar_latex(parte))
        elif parte.startswith("@") and parte[1:] in claves_validas:
            clave = parte[1:]
            cmd = r"\cite" if es_num else r"\citet"
            salida.append(f"{cmd}{{{clave}}}")
        else:
            salida.append(escapar_latex(parte))
    return "".join(salida)


def renderizar_latex(
    doc_ir: ir_mod.DocumentoIR,
    *,
    tema: Optional[str] = None,
    estilo_citas: Optional[str] = None,
    nombre_bib: str = "referencias.bib",
    tarea: Optional[Union[Path, str]] = None,
) -> Tuple[str, str]:
    """Renderiza un `DocumentoIR` a `(codigo_tex, contenido_bib)`."""
    meta = doc_ir.meta
    tema_key = str(tema or meta.get("tema") or meta.get("formato") or "paper").strip().lower()
    if tema_key in ("arxiv", "preprint"):
        tema_key = "paper"
    es_dos_col = tema_key in ("ieee", "dos-columnas", "twocolumn")
    es_apa = tema_key in ("apa", "apa7")

    estilo_c = str(estilo_citas or meta.get("estilo_citas") or meta.get("citas") or ("ieee" if es_dos_col else "apa7")).strip().lower()
    if estilo_c == "apa":
        estilo_c = "apa7"

    claves_validas = {r.clave for r in doc_ir.referencias}
    titulo_tex = escapar_latex(doc_ir.titulo)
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

    # Geometría y clase según preset
    if es_apa:
        clase_opts = "12pt,letterpaper"
        geom = "margin=1in"
        fuente_pkg = r"\usepackage{times}"
        interlineado = r"\usepackage{setspace}" + "\n" + r"\doublespacing"
    elif es_dos_col:
        clase_opts = "10pt,a4paper,twocolumn"
        geom = "top=0.8in,bottom=0.85in,left=0.7in,right=0.7in,columnsep=0.25in"
        fuente_pkg = r"\usepackage{XCharter}"
        interlineado = r"\linespread{1.08}"
    else:
        # Preset `paper` estilo Google Research / DeepMind (2609.14858v2.pdf)
        clase_opts = "11pt,a4paper"
        geom = "top=0.95in,bottom=0.85in,left=0.87in,right=0.87in"
        fuente_pkg = r"\usepackage{XCharter}"
        interlineado = r"\linespread{1.15}"

    natbib_opts = "numbers,sort&compress" if estilo_c in ("ieee", "vancouver") else "authoryear,round"
    bib_style = "unsrtnat" if estilo_c in ("ieee", "vancouver") else "plainnat"

    titulo_hdr_tex = escapar_latex(_truncar_titulo_cabecera(doc_ir.titulo, max_chars=72))
    preambulo = [
        f"\\documentclass[{clase_opts}]{{article}}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage[spanish,es-tabla]{babel}",
        f"\\usepackage[{geom}]{{geometry}}",
        fuente_pkg,
        interlineado,
        r"\usepackage{microtype}",
        r"\usepackage{amsmath,amssymb,amsfonts}",
        r"\usepackage{booktabs}",
        r"\usepackage{graphicx}",
        r"\usepackage{xcolor}",
        r"\usepackage{listings}",
        r"\usepackage{fancyhdr}",
        f"\\usepackage[{natbib_opts}]{{natbib}}",
        r"\usepackage[hidelinks,colorlinks=true,linkcolor=blue!50!black,citecolor=blue!50!black,urlcolor=blue!50!black]{hyperref}",
        "",
        r"\lstset{basicstyle=\ttfamily\footnotesize,breaklines=true,frame=single,rulecolor=\color{black!20},backgroundcolor=\color{black!3}}",
        "",
        r"\pagestyle{fancy}",
        r"\fancyhf{}",
        f"\\fancyhead[C]{{\\footnotesize\\color{{gray}} {titulo_hdr_tex}}}",
        r"\fancyfoot[C]{\small\thepage}",
        r"\renewcommand{\headrulewidth}{0.4pt}",
        r"\renewcommand{\footrulewidth}{0pt}",
        "",
        r"\begin{document}",
    ]

    cuerpo: List[str] = []

    # Cabecera / Portada
    if es_apa:
        cuerpo.extend([
            r"\thispagestyle{plain}",
            r"\begin{center}",
            r"\vspace*{2cm}",
            f"{{\\bfseries {titulo_tex}}}\\\\[1em]",
            *(f"{escapar_latex(linea)}\\\\" for linea in ed.lineas_portada_autoria),
            *( [f"{escapar_latex(', '.join(x for x in (carrera, institucion) if x))}\\\\"] if (carrera or institucion) else [] ),
            *( [f"{escapar_latex(subtitulo)}\\\\"] if subtitulo else [] ),
            *( [f"{escapar_latex(docente)}\\\\"] if docente else [] ),
            *( [f"{escapar_latex(fecha)}\\\\"] if fecha else [] ),
            r"\end{center}",
            r"\newpage",
        ])
        if resumen:
            cuerpo.extend([
                r"\begin{center}\textbf{Resumen}\end{center}",
                r"\noindent " + _formatear_inline_latex(resumen, claves_validas, estilo_c),
                *(
                    [r"\par\textit{Palabras clave: }" + escapar_latex(", ".join(palabras_clave))]
                    if palabras_clave
                    else []
                ),
                r"\newpage",
            ])
    else:
        cuerpo.extend([
            r"\thispagestyle{plain}",
            f"{{\\LARGE\\bfseries\\noindent {titulo_tex}\\par}}",
            r"\vspace{0.5em}",
            f"{{\\noindent\\bfseries\\small {escapar_latex(ed.linea_autores)}\\par}}",
        ])
        meta_linea = " $\\cdot$ ".join(escapar_latex(x) for x in (institucion, carrera, subtitulo, fecha) if x)
        if meta_linea:
            cuerpo.append(f"{{\\noindent\\footnotesize\\color{{gray}} {meta_linea}\\par}}")
        cuerpo.append(r"\vspace{0.8em}")
        if resumen:
            cuerpo.append(r"\noindent{\small " + _formatear_inline_latex(resumen, claves_validas, estilo_c) + r"\par}")
        if palabras_clave:
            cuerpo.append(
                r"\vspace{0.4em}\noindent{\footnotesize\color{gray}\textbf{\textit{Palabras clave: }} "
                + escapar_latex(", ".join(palabras_clave))
                + r"\par}"
            )
        if enlaces:
            cuerpo.append(
                r"\vspace{0.4em}\noindent{\footnotesize\ttfamily\color{gray} "
                + " | ".join(escapar_latex(e) for e in enlaces)
                + r"\par}"
            )
        if contacto:
            cuerpo.append(
                f"\\begingroup\\renewcommand\\thefootnote{{}}\\footnote{{Correspondencia: {escapar_latex(contacto)}}}\\addtocounter{{footnote}}{{-1}}\\endgroup"
            )
        cuerpo.append(r"\vspace{0.4em}\noindent\color{black!20}\rule{\linewidth}{0.6pt}\color{black}\vspace{0.8em}")

    # Recorrido de bloques del IR
    en_lista: Optional[str] = None  # "itemize" | "enumerate" | None

    def _cerrar_lista() -> None:
        nonlocal en_lista
        if en_lista is not None:
            cuerpo.append(f"\\end{{{en_lista}}}")
            en_lista = None

    sec_cmds = {1: "section", 2: "subsection", 3: "subsubsection", 4: "paragraph", 5: "subparagraph"}

    for nodo in doc_ir.bloques:
        if isinstance(nodo, ir_mod.ListaItemIR):
            tipo_l = "enumerate" if nodo.ordenado else "itemize"
            if en_lista != tipo_l:
                _cerrar_lista()
                cuerpo.append(f"\\begin{{{tipo_l}}}")
                en_lista = tipo_l
            cuerpo.append("  \\item " + _formatear_inline_latex(nodo.texto, claves_validas, estilo_c))
            continue

        _cerrar_lista()

        if isinstance(nodo, ir_mod.SaltoPaginaIR):
            cuerpo.append(r"\newpage")
        elif isinstance(nodo, ir_mod.EncabezadoIR):
            cmd = sec_cmds.get(min(max(nodo.nivel, 1), 5), "section")
            crit_com = f" % criterios: {', '.join(nodo.criterios)}" if nodo.criterios else ""
            texto_sec = (
                _RE_PREFIJO_NUM_SECCION.sub("", nodo.texto).strip() or nodo.texto
                if nodo.nivel <= 3
                else nodo.texto
            )
            cuerpo.append(f"\\{cmd}{{{escapar_latex(texto_sec)}}}{crit_com}")
        elif isinstance(nodo, ir_mod.ParrafoIR):
            cuerpo.append(_formatear_inline_latex(nodo.texto, claves_validas, estilo_c) + "\n")
        elif isinstance(nodo, ir_mod.CitaBloqueIR):
            cuerpo.extend([
                r"\begin{quote}",
                f"\\textbf{{{escapar_latex(nodo.etiqueta)}:}} \\textit{{{_formatear_inline_latex(nodo.texto, claves_validas, estilo_c)}}}",
                r"\end{quote}",
            ])
        elif isinstance(nodo, ir_mod.CodigoIR):
            cuerpo.extend([
                r"\begin{lstlisting}",
                nodo.codigo,
                r"\end{lstlisting}",
            ])
        elif isinstance(nodo, ir_mod.EcuacionIR):
            # Preserva 100% del LaTeX matemático nativo (align, bmatrix, sum, int, etc.)
            expr = nodo.expresion.strip()
            if expr.startswith(r"\begin{"):
                cuerpo.append(expr)
            else:
                cuerpo.extend([r"\begin{equation}", f"  {expr}", r"\end{equation}"])
            if nodo.leyenda:
                cuerpo.append(f"\\begin{{center}}\\footnotesize\\textit{{{escapar_latex(nodo.leyenda)}}}\\end{{center}}")
        elif isinstance(nodo, ir_mod.TablaIR):
            ncols = len(nodo.encabezados)
            spec = "l" * ncols
            entorno_tbl = "table*" if (es_dos_col and ncols >= 4) else "table"
            cuerpo.extend([
                f"\\begin{{{entorno_tbl}}}[htbp]",
                r"\centering",
                r"\small",
                r"\resizebox{\ifdim\width>\linewidth\linewidth\else\width\fi}{!}{%",
                f"\\begin{{tabular}}{{{spec}}}",
                r"\toprule",
                " & ".join(
                    f"\\textbf{{{_formatear_inline_latex(h, claves_validas, estilo_c)}}}" for h in nodo.encabezados
                ) + r" \\",
                r"\midrule",
            ])
            for fila in nodo.filas:
                cuerpo.append(
                    " & ".join(_formatear_inline_latex(c, claves_validas, estilo_c) for c in fila) + r" \\"
                )
            cuerpo.extend([r"\bottomrule", r"\end{tabular}%", "}", f"\\end{{{entorno_tbl}}}"])
        elif isinstance(nodo, ir_mod.FiguraIR):
            pie_tex = _formatear_inline_latex(nodo.pie or nodo.alt, claves_validas, estilo_c)
            ruta_tex = nodo.ruta.replace("\\", "/")
            cuerpo.extend([
                r"\begin{figure}[htbp]",
                r"\centering",
                f"\\includegraphics[width=0.88\\linewidth]{{{ruta_tex}}}",
                f"\\caption{{{pie_tex}}}",
                r"\end{figure}",
            ])

    _cerrar_lista()

    contenido_bib = ir_mod.generar_bibtex(doc_ir.referencias)
    if doc_ir.referencias:
        cuerpo.extend([
            "",
            f"\\bibliographystyle{{{bib_style}}}",
            f"\\bibliography{{{Path(nombre_bib).stem}}}",
        ])

    cuerpo.append(r"\end{document}")
    return "\n".join(preambulo + cuerpo) + "\n", contenido_bib


def _ejecutar_compilador_latex(
    nombre: str, binario: str, ruta_tex: Path, *, timeout: int
) -> Tuple[Optional[Path], Optional[str]]:
    """Ejecuta un compilador LaTeX concreto y devuelve `(ruta_pdf, error)`."""
    import os

    carpeta = ruta_tex.parent
    env_utf8 = plataforma.entorno_utf8()
    pdf = ruta_tex.with_suffix(".pdf")

    if nombre == "tectonic":
        cmd = [binario, "--outdir", str(carpeta)]
        bundle_url = os.environ.get("TECTONIC_BUNDLE_URL", "").strip()
        if bundle_url:
            cmd.extend(["-w", bundle_url])
        cmd.append(str(ruta_tex))
        try:
            r = subprocess.run(
                cmd,
                cwd=carpeta,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=env_utf8,
            )
        except subprocess.TimeoutExpired:
            return None, f"Compilación LaTeX ({nombre}) excedió el timeout de {timeout} s."
        if r.returncode == 0 and pdf.is_file():
            return pdf, None
        return None, f"{nombre} terminó con código {r.returncode}: {(r.stderr or r.stdout or '').strip()[-400:]}"

    cmd = [binario, "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={carpeta}", str(ruta_tex)]
    try:
        r = subprocess.run(
            cmd, cwd=carpeta, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env_utf8,
        )
        if r.returncode != 0:
            return None, f"{nombre} terminó con código {r.returncode}: {(r.stderr or r.stdout or '').strip()[-400:]}"

        # Buscar `bibtex` primero junto al binario LaTeX (p. ej. TinyTeX fuera de PATH) y luego en PATH
        bib_hermano = Path(binario).resolve().parent / ("bibtex.exe" if plataforma.es_windows() else "bibtex")
        bibtex_bin = str(bib_hermano) if bib_hermano.is_file() else shutil.which("bibtex")
        if bibtex_bin and (carpeta / f"{ruta_tex.stem}.aux").is_file() and (carpeta / f"{ruta_tex.stem}_referencias.bib").is_file():
            subprocess.run(
                [bibtex_bin, ruta_tex.stem], cwd=carpeta, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env_utf8, check=False,
            )
            for _ in range(2):
                r = subprocess.run(
                    cmd, cwd=carpeta, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env_utf8,
                )
    except subprocess.TimeoutExpired:
        return None, f"Compilación LaTeX ({nombre}) excedió el timeout de {timeout} s."

    if r.returncode == 0 and pdf.is_file():
        return pdf, None
    return None, f"{nombre} terminó con código {r.returncode}: {(r.stderr or r.stdout or '').strip()[-400:]}"


def compilar_pdf_latex(ruta_tex: Path, *, timeout: int = 120) -> Tuple[Optional[Path], Optional[str], Optional[str]]:
    """Compila un `.tex` a `.pdf` con fallback automático en cadena sobre los compiladores disponibles."""
    disponibles = plataforma.listar_compiladores_latex()
    if not disponibles:
        guia = plataforma.instrucciones_instalacion_motor("latex")
        return (
            None,
            None,
            f"No se encontró compilador LaTeX (xelatex/lualatex/pdflatex/tectonic). Instala con: {guia}.",
        )

    ruta_tex = Path(ruta_tex).resolve()
    errores: list[str] = []
    ultimo_nombre = disponibles[0][0]
    for nombre, binario in disponibles:
        ultimo_nombre = nombre
        pdf, err = _ejecutar_compilador_latex(nombre, binario, ruta_tex, timeout=timeout)
        if pdf is not None:
            return pdf, nombre, None
        if err:
            errores.append(err)
    return None, ultimo_nombre, " | ".join(errores)


def compilar_ir_a_latex(
    doc_ir: ir_mod.DocumentoIR,
    *,
    salida: Optional[Union[str, Path]] = None,
    tema: Optional[str] = None,
    estilo_citas: Optional[str] = None,
    compilar_pdf: bool = True,
    tarea: Optional[Union[Path, str]] = None,
) -> ResultadoLatex:
    """Exporta `DocumentoIR` a `.tex` (+ `.bib`) y opcionalmente compila a `.pdf`."""
    if salida is not None:
        ruta_tex = Path(salida).resolve()
        if ruta_tex.suffix.lower() != ".tex":
            ruta_tex = ruta_tex.with_suffix(".tex")
    elif doc_ir.ruta_origen is not None:
        ruta_tex = doc_ir.ruta_origen.with_suffix(".tex")
    else:
        ruta_tex = (Path.cwd() / "documento.tex").resolve()

    ruta_tex.parent.mkdir(parents=True, exist_ok=True)
    nombre_bib = f"{ruta_tex.stem}_referencias.bib"
    codigo_tex, contenido_bib = renderizar_latex(
        doc_ir, tema=tema, estilo_citas=estilo_citas, nombre_bib=nombre_bib, tarea=tarea
    )
    ruta_tex.write_text(codigo_tex, encoding="utf-8")

    ruta_bib: Optional[Path] = None
    if contenido_bib.strip():
        ruta_bib = ruta_tex.parent / nombre_bib
        ruta_bib.write_text(contenido_bib, encoding="utf-8")

    if not compilar_pdf:
        return ResultadoLatex(ruta_tex=ruta_tex, ruta_bib=ruta_bib)

    pdf, comp_usado, err = compilar_pdf_latex(ruta_tex)
    return ResultadoLatex(
        ruta_tex=ruta_tex,
        ruta_bib=ruta_bib,
        ruta_pdf=pdf,
        compilador_usado=comp_usado,
        error_compilacion=err,
    )
