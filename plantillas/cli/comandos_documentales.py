# -*- coding: utf-8 -*-
"""Comandos de ingeniería documental: rubrica, esqueleto, generar, comprobar y auditar."""
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

_PLANTILLAS_DIR = str(Path(__file__).resolve().parent.parent)
if _PLANTILLAS_DIR not in sys.path:
    sys.path.insert(0, _PLANTILLAS_DIR)

if __package__ and "." in __package__:
    from ..auditoria import comprobar as comp
    from ..auditoria import esqueleto as esq
    from ..auditoria import ficha, verificador_citas
    from ..auditoria import rubrica as rub
    from ..backends import backend_latex, backend_typst
    from ..nucleo import config as cfg_mod
    from ..nucleo import ir_documento, plataforma
    from ..wordml import apa_docx, markdown_docx
else:
    from auditoria import comprobar as comp  # type: ignore[no-redef]
    from auditoria import esqueleto as esq  # type: ignore[no-redef]
    from auditoria import ficha, verificador_citas  # type: ignore[no-redef]
    from auditoria import rubrica as rub  # type: ignore[no-redef]
    from backends import backend_latex, backend_typst  # type: ignore[no-redef]
    from nucleo import config as cfg_mod  # type: ignore[no-redef]
    from nucleo import ir_documento, plataforma  # type: ignore[no-redef]
    from wordml import apa_docx, markdown_docx  # type: ignore[no-redef]



def cmd_rubrica(args, carpeta_tarea_fn: Callable[[str], Path]) -> None:
    """Muestra o importa la rúbrica de una tarea académica."""
    carpeta = carpeta_tarea_fn(args.tarea)
    tarea_md = carpeta / "TAREA.md"
    if getattr(args, "importar", None):
        origen = Path(args.importar)
        if not origen.is_absolute() and not origen.exists():
            origen = carpeta / origen
        if not origen.exists():
            sys.exit(f"No existe {args.importar}")
        if origen.suffix.lower() not in (".docx", ".pdf"):
            sys.exit(
                "Solo se importan rúbricas en .docx o .pdf. Para una imagen, copia los "
                "criterios a la tabla de TAREA.md (o pídeselo al agente)."
            )
        try:
            criterios = rub.importar(origen)
        except (ValueError, RuntimeError) as exc:
            sys.exit(f"Error al importar rúbrica: {exc}")
        if not criterios:
            sys.exit(f"No encontré ninguna tabla de rúbrica en {origen.name}.")
        existentes = rub.leer(tarea_md)
        if existentes and not getattr(args, "forzar", False):
            sys.exit(f"TAREA.md ya tiene {len(existentes)} criterios; usa --forzar para sustituirlos.")
        rub.escribir(tarea_md, criterios)
        print(f"Importados {len(criterios)} criterios de {origen.name} a TAREA.md. Revísalos.")

    criterios = rub.leer(tarea_md)
    if not criterios:
        sys.exit(
            "TAREA.md no tiene rúbrica todavía: rellena la tabla de la sección Rúbrica "
            "o usa --importar <rubrica.docx>."
        )
    total = sum(c.puntaje or 0 for c in criterios)
    ancho = max(len(c.id) for c in criterios)
    for c in criterios:
        pct = f"{100 * c.puntaje / total:4.0f} %" if total and c.puntaje is not None else "     "
        tipo = " (transversal)" if c.transversal else " (referencias)" if c.de_referencias else ""
        print(f"  {c.id:<{ancho}}  {comp.formato_puntaje(c):>9}  {pct}  {c.texto}{tipo}")
    print(
        f"  Total: {rub.formatear_puntaje(total)} pts"
        if total
        else "  Sin puntajes: el reparto de extensión será a partes iguales."
    )
    if any(re.fullmatch(r"C\d+", c.id) is None for c in criterios):
        print("  (IDs propios: úsalos tal cual en criterios=\"...\")")


def cmd_esqueleto(
    args, carpeta_tarea_fn: Callable[[str], Path], ruta_relativa_fn: Callable[[Path], str]
) -> None:
    """Escribe en generar_documento.py el esqueleto estructurado por criterio."""
    carpeta = carpeta_tarea_fn(args.tarea)
    tarea = ficha.leer_tarea(carpeta)
    criterios = rub.leer(tarea.ruta)
    if not criterios:
        sys.exit("TAREA.md no tiene rúbrica: sin ella no hay esqueleto que generar.")
    script = carpeta / "generar_documento.py"
    if not script.exists():
        sys.exit("No existe generar_documento.py en la tarea.")
    if "| ID |" not in tarea.ruta.read_text(encoding="utf-8"):
        rub.escribir(tarea.ruta, criterios)
    try:
        esq.aplicar(
            script,
            criterios,
            getattr(args, "palabras", None) or tarea.extension,
            forzar=getattr(args, "forzar", False),
        )
    except (ValueError, FileExistsError) as e:
        sys.exit(str(e))
    total = getattr(args, "palabras", None) or tarea.extension or esq.PALABRAS_POR_DEFECTO
    print(
        f"Esqueleto escrito en {ruta_relativa_fn(script)}: {len(criterios)} criterios, "
        f"~{total} palabras en total."
    )
    print("  Cada sección lleva un comentario con su criterio, peso y extensión orientativa.")


def _ejecutar_backend_cientifico(
    doc_ir: ir_documento.DocumentoIR,
    motor: str,
    args,
    ruta_relativa_fn: Callable[[Path], str],
    *,
    salida: Optional[str] = None,
    carpeta_tarea: Optional[Path] = None,
) -> int:
    """Ejecuta el backend LaTeX o Typst, audita rúbrica/citas sobre el IR y devuelve código de salida."""
    sin_pdf = bool(getattr(args, "sin_pdf", False))
    tema = getattr(args, "tema", None)
    citas = getattr(args, "citas", None)
    fallo_comp = False

    if motor == "latex":
        res_tex = backend_latex.compilar_ir_a_latex(
            doc_ir,
            salida=salida,
            tema=tema,
            estilo_citas=citas,
            compilar_pdf=not sin_pdf,
            tarea=carpeta_tarea,
        )
        artefacto = res_tex.ruta_tex
        print(f"LaTeX generado: {ruta_relativa_fn(res_tex.ruta_tex)}")
        if res_tex.ruta_bib:
            print(f"BibTeX generado: {ruta_relativa_fn(res_tex.ruta_bib)}")
        if not sin_pdf:
            if res_tex.ruta_pdf:
                print(f"PDF generado ({res_tex.compilador_usado}): {ruta_relativa_fn(res_tex.ruta_pdf)}")
            elif res_tex.error_compilacion:
                if res_tex.compilador_usado is not None:
                    print(f"[error] {res_tex.error_compilacion}", file=sys.stderr)
                    fallo_comp = True
                else:
                    print(f"[aviso] {res_tex.error_compilacion}")
                    print("        Los archivos .tex/.bib quedan listos para Overleaf, arXiv o tectonic/xelatex.")
    else:
        res_typ = backend_typst.compilar_ir_a_typst(
            doc_ir,
            salida=salida,
            tema=tema,
            estilo_citas=citas,
            compilar_pdf=not sin_pdf,
            tarea=carpeta_tarea,
        )
        artefacto = res_typ.ruta_typ
        print(f"Typst generado: {ruta_relativa_fn(res_typ.ruta_typ)}")
        if res_typ.ruta_bib:
            print(f"BibTeX generado: {ruta_relativa_fn(res_typ.ruta_bib)}")
        if not sin_pdf:
            if res_typ.ruta_pdf:
                print(f"PDF generado ({res_typ.motor_usado}): {ruta_relativa_fn(res_typ.ruta_pdf)}")
            elif res_typ.error_compilacion:
                if res_typ.motor_usado is not None:
                    print(f"[error] {res_typ.error_compilacion}", file=sys.stderr)
                    fallo_comp = True
                else:
                    print(f"[aviso] {res_typ.error_compilacion}")

    ok_auditoria = True
    carpeta_eval = carpeta_tarea
    if carpeta_eval is None and doc_ir.ruta_origen is not None and (doc_ir.ruta_origen.parent / "TAREA.md").is_file():
        carpeta_eval = doc_ir.ruta_origen.parent
    if carpeta_eval is not None and (carpeta_eval / "TAREA.md").is_file():
        print()
        inf = comp.comprobar_ir(carpeta_eval, doc_ir, artefacto=artefacto)
        if inf.coberturas:
            comp.actualizar_tarea(carpeta_eval, inf)
        comp.imprimir(inf, carpeta_eval)
        ok_auditoria = inf.ok

    citas_ok = True
    if getattr(args, "verificar_citas", False):
        print()
        inf_citas = verificador_citas.verificar_ir(doc_ir)
        verificador_citas.imprimir_informe(inf_citas, origen=ruta_relativa_fn(artefacto))
        citas_ok = inf_citas.ok()

    return 0 if (not fallo_comp and ok_auditoria and citas_ok) else 1


def cmd_generar(
    args,
    carpeta_tarea_fn: Callable[[str], Path],
    python_del_repo_fn: Callable[[], str],
    ruta_relativa_fn: Callable[[Path], str],
    convertir_pdf_fn: Callable[[list, Optional[Path]], int],
    raiz: Path,
) -> None:
    """Ejecuta generar_documento.py o compila documento.md, audita el Word y exporta a PDF."""
    carpeta = carpeta_tarea_fn(args.tarea)
    script = carpeta / "generar_documento.py"
    doc_md = carpeta / "documento.md"
    motor_arg = str(getattr(args, "motor", None) or "").strip().lower()
    usar_md = (
        bool(getattr(args, "desde_md", False))
        or motor_arg in ("latex", "typst")
        or (doc_md.exists() and not script.exists())
    )

    if usar_md:
        if not doc_md.exists():
            sys.exit(f"No existe {ruta_relativa_fn(doc_md)}")
        try:
            doc_ir = ir_documento.parsear_archivo_markdown(doc_md)
        except (FileNotFoundError, ValueError, KeyError) as exc:
            sys.exit(f"Error al parsear {ruta_relativa_fn(doc_md)}: {exc}")
        motor = str(getattr(args, "motor", None) or doc_ir.meta.get("motor") or "docx").strip().lower()
        salida_md: Optional[Path] = None
        if not doc_ir.meta.get("salida"):
            ext_motor = {"latex": ".tex", "typst": ".typ"}.get(motor, ".docx")
            try:
                cfg_mod.cargar()
                salida_md = carpeta / apa_docx.nombre_entregable(
                    carpeta.name,
                    extension=ext_motor,
                    tarea=carpeta,
                    modalidad=str(doc_ir.meta["modalidad"]) if doc_ir.meta.get("modalidad") is not None else None,
                    grupo=str(doc_ir.meta["grupo"]) if doc_ir.meta.get("grupo") is not None else None,
                    integrantes=(
                        doc_ir.meta.get("integrantes")
                        or doc_ir.meta.get("autor")
                        or doc_ir.meta.get("estudiante")
                    ),
                )
            except cfg_mod.ConfigError:
                salida_md = None
        if motor in ("latex", "typst"):
            sys.exit(
                _ejecutar_backend_cientifico(
                    doc_ir,
                    motor,
                    args,
                    ruta_relativa_fn,
                    salida=str(salida_md) if salida_md is not None else None,
                    carpeta_tarea=carpeta,
                )
            )
        try:
            markdown_docx.compilar_ir_a_docx(
                doc_ir,
                salida=salida_md,
                tema=getattr(args, "tema", None),
                estilo_citas=getattr(args, "citas", None),
                tarea=carpeta,
            )
        except (FileNotFoundError, ValueError, KeyError) as exc:
            sys.exit(f"Error al compilar {ruta_relativa_fn(doc_md)}: {exc}")
    else:
        if not script.exists():
            sys.exit(f"No existe {ruta_relativa_fn(script)} ni {ruta_relativa_fn(doc_md)}")
        r = subprocess.run([python_del_repo_fn(), str(script)], cwd=raiz, env=plataforma.entorno_utf8())
        if r.returncode != 0:
            sys.exit(f"generar_documento.py terminó con error ({r.returncode}).")
    print()
    sin_pdf_gen = bool(getattr(args, "sin_pdf", False))
    inf = comp.comprobar(carpeta, comprobar_frescura_pdf=sin_pdf_gen)
    if inf.coberturas:
        comp.actualizar_tarea(carpeta, inf)
    comp.imprimir(inf, carpeta)
    citas_ok = True
    if getattr(args, "verificar_citas", False) and inf.docx:
        print()
        inf_citas = verificador_citas.verificar_docx(inf.docx)
        verificador_citas.imprimir_informe(inf_citas, origen=ruta_relativa_fn(inf.docx))
        citas_ok = inf_citas.ok()
    fallo_pdf = False
    if not getattr(args, "sin_pdf", False) and inf.docx:
        print()
        fallo_pdf = convertir_pdf_fn([inf.docx], raiz) > 0
    sys.exit(0 if inf.ok and citas_ok and not fallo_pdf else 1)


def cmd_compilar(
    args,
    ruta_relativa_fn: Callable[[Path], str],
    convertir_pdf_fn: Callable[[list, Optional[Path]], int],
    raiz: Path,
) -> None:
    """Compila un archivo Markdown con frontmatter YAML mediante el motor elegido (docx, latex o typst)."""
    origen = Path(args.archivo).resolve()
    if not origen.is_file():
        sys.exit(f"No existe el archivo Markdown: {args.archivo}")

    try:
        doc_ir = ir_documento.parsear_archivo_markdown(origen)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        sys.exit(f"Error al parsear {origen.name}: {exc}")

    motor = str(getattr(args, "motor", None) or doc_ir.meta.get("motor") or "docx").strip().lower()
    if motor not in ("docx", "latex", "typst"):
        sys.exit(f"Motor de compilación no soportado: {motor!r} (usa: docx, latex o typst).")

    if motor in ("latex", "typst"):
        sys.exit(
            _ejecutar_backend_cientifico(
                doc_ir, motor, args, ruta_relativa_fn, salida=getattr(args, "salida", None)
            )
        )

    sin_pdf = bool(getattr(args, "sin_pdf", False))

    try:
        docx_generado = markdown_docx.compilar_ir_a_docx(
            doc_ir,
            salida=getattr(args, "salida", None),
            tema=getattr(args, "tema", None),
            estilo_citas=getattr(args, "citas", None),
        )
    except (FileNotFoundError, ValueError, KeyError) as exc:
        sys.exit(f"Error al compilar {origen.name}: {exc}")

    ok = True
    if (origen.parent / "TAREA.md").is_file():
        print()
        inf = comp.comprobar(origen.parent, docx=docx_generado, comprobar_frescura_pdf=sin_pdf)
        if inf.coberturas:
            comp.actualizar_tarea(origen.parent, inf)
        comp.imprimir(inf, origen.parent)
        ok = inf.ok

    if getattr(args, "verificar_citas", False):
        print()
        inf_citas = verificador_citas.verificar_docx(docx_generado)
        verificador_citas.imprimir_informe(inf_citas, origen=ruta_relativa_fn(docx_generado))
        ok = ok and inf_citas.ok()

    fallo_pdf = False
    if not sin_pdf:
        print()
        fallo_pdf = convertir_pdf_fn([docx_generado], raiz) > 0
    else:
        print(f"DOCX compilado: {ruta_relativa_fn(docx_generado)}")

    sys.exit(0 if ok and not fallo_pdf else 1)


def cmd_comprobar(
    args,
    carpeta_tarea_fn: Callable[[str], Path],
    materias_dir: Path,
    ruta_relativa_fn: Optional[Callable[[Path], str]] = None,
) -> None:
    """Verifica el archivo Word generado frente a la rúbrica."""
    if getattr(args, "todas", False) or getattr(args, "tarea", None) in ("todas", "todo", "--todas"):
        cmd_auditar(args, materias_dir)
        return
    carpeta = carpeta_tarea_fn(args.tarea)
    inf = comp.comprobar(carpeta, getattr(args, "docx", None))
    if getattr(args, "actualizar", False) and inf.coberturas:
        comp.actualizar_tarea(carpeta, inf)
    comp.imprimir(inf, carpeta)
    if getattr(args, "actualizar", False) and inf.coberturas:
        print("  TAREA.md: columna «Dónde se cumple» actualizada.")
    citas_ok = True
    if getattr(args, "verificar_citas", False) and inf.docx:
        print()
        if inf.docx.suffix.lower() == ".docx":
            inf_citas = verificador_citas.verificar_docx(inf.docx)
            origen_lbl = ruta_relativa_fn(inf.docx) if ruta_relativa_fn else str(inf.docx)
        elif (carpeta / "documento.md").is_file():
            doc_md = carpeta / "documento.md"
            inf_citas = verificador_citas.verificar_markdown(doc_md)
            origen_lbl = ruta_relativa_fn(doc_md) if ruta_relativa_fn else str(doc_md)
        else:
            inf_citas = None
            origen_lbl = ""
        if inf_citas is not None:
            verificador_citas.imprimir_informe(inf_citas, origen=origen_lbl)
            citas_ok = inf_citas.ok()
    sys.exit(0 if inf.ok and citas_ok else 1)


def cmd_verificar_citas(
    args,
    carpeta_tarea_fn: Callable[[str], Path],
    ruta_relativa_fn: Callable[[Path], str],
) -> None:
    """Verifica la existencia real de las referencias bibliográficas de un .docx, .md o carpeta de tarea."""
    ruta_raw = Path(args.objetivo)
    if ruta_raw.is_file() and ruta_raw.suffix.lower() == ".md":
        md_path = ruta_raw.resolve()
        informe = verificador_citas.verificar_markdown(md_path)
        verificador_citas.imprimir_informe(informe, origen=ruta_relativa_fn(md_path))
        sys.exit(0 if informe.ok(estricto=getattr(args, "estricto", False)) else 1)
    if ruta_raw.is_file() and ruta_raw.suffix.lower() == ".docx":
        docx_path = ruta_raw.resolve()
    else:
        carpeta = carpeta_tarea_fn(args.objetivo)
        encontrado = comp.buscar_docx(carpeta)
        if not encontrado:
            doc_md = carpeta / "documento.md"
            if doc_md.is_file():
                informe = verificador_citas.verificar_markdown(doc_md)
                verificador_citas.imprimir_informe(informe, origen=ruta_relativa_fn(doc_md))
                sys.exit(0 if informe.ok(estricto=getattr(args, "estricto", False)) else 1)
            sys.exit(f"No hay ningún .docx ni documento.md en {ruta_relativa_fn(carpeta)}")
        docx_path = encontrado

    informe = verificador_citas.verificar_docx(docx_path)
    verificador_citas.imprimir_informe(informe, origen=ruta_relativa_fn(docx_path))
    sys.exit(0 if informe.ok(estricto=getattr(args, "estricto", False)) else 1)


def cmd_auditar(args, materias_dir: Path) -> None:
    """Audita recursivamente todas las tareas académicas del repositorio."""
    solo_materia = getattr(args, "materia", None)
    resultados = comp.auditar_todo(materias_dir, solo_materia)
    if getattr(args, "actualizar", False):
        for carpeta, inf in resultados:
            if inf.coberturas:
                comp.actualizar_tarea(carpeta, inf)
        print("  Columnas «Dónde se cumple» actualizadas en cada TAREA.md.\n")
    ok = comp.imprimir_auditoria_global(resultados)
    sys.exit(0 if ok else 1)
