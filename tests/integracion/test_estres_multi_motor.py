# -*- coding: utf-8 -*-
"""Pruebas de estrés y regresión multi-motor (DOCX/OMML, LaTeX, Typst, IR y comprobar)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from plantillas.auditoria import comprobar
from plantillas.backends import backend_latex, backend_typst
from plantillas.nucleo import ir_documento
from plantillas.wordml import markdown_docx, omml


class TestEstresYRegresionesMultiMotor(unittest.TestCase):
    def test_titulo_largo_con_corchetes_no_rompe_header_typst(self) -> None:
        doc_ir = ir_documento.DocumentoIR(
            meta={
                "titulo": "Evaluación Formal de Resiliencia 100% en Arquitecturas Zero-Trust & mTLS [v2.0]",
                "autor": "Ana Pérez",
            },
            bloques=[ir_documento.ParrafoIR(texto="Contenido de prueba.")],
        )
        for tema in ("paper", "ieee"):
            typ_src, _ = backend_typst.renderizar_typst(doc_ir, tema=tema)
            self.assertNotIn(r"\[v2.0\]);", typ_src)
            self.assertIn("Zero-Trust &...]", typ_src)

    def test_maquetacion_latex_sin_numeracion_duplicada_y_tablas_ajustadas(self) -> None:
        doc_ir = ir_documento.DocumentoIR(
            meta={"titulo": "Evaluación Formal de Resiliencia 100% en Arquitecturas Zero-Trust & mTLS [v2.0]"},
            bloques=[
                ir_documento.EncabezadoIR(nivel=1, texto="2. Comparativa Tabular", criterios=["C1"]),
                ir_documento.TablaIR(
                    encabezados=["C1", "C2", "C3", "C4", "C5"],
                    filas=[["a", "b", "c", "d", "e"]],
                ),
            ],
        )
        tex_src, _ = backend_latex.renderizar_latex(doc_ir, tema="paper")
        self.assertIn(r"\section{Comparativa Tabular}", tex_src)
        self.assertNotIn(r"\section{2. Comparativa Tabular}", tex_src)
        self.assertIn(r"\resizebox{\ifdim\width>\linewidth\linewidth\else\width\fi}{!}", tex_src)

        tex_ieee, _ = backend_latex.renderizar_latex(doc_ir, tema="ieee")
        self.assertIn(r"\begin{table*}[htbp]", tex_ieee)

        typ_ieee, _ = backend_typst.renderizar_typst(doc_ir, tema="ieee")
        self.assertIn('#place(top + center, scope: "parent", float: true)[', typ_ieee)

    def test_operadores_latex_normalizados_en_omml_y_typst(self) -> None:
        expr = r"\text{Latencia}_{\max}(x) \leq \log_2(1 + \exp(\sin(\theta))) + \lim_{n \to \infty} \min(a, b)"
        norm = omml.normalizar_latex_a_unicode(expr)
        for cmd in (r"\max", r"\log", r"\exp", r"\sin", r"\lim", r"\min"):
            self.assertNotIn(cmd, norm)
        self.assertIn("max", norm)
        self.assertIn("log", norm)
        self.assertIn("lim", norm)

        typ_math = backend_typst._latex_math_a_typst(expr)
        for cmd in (r"\max", r"\log", r"\exp", r"\sin", r"\lim", r"\min"):
            self.assertNotIn(cmd, typ_math)

    def test_ir_soporta_corchetes_en_alt_imagen_y_vallas_anidadas_commonmark(self) -> None:
        md = (
            "---\n"
            'titulo: "Prueba IR Compleja"\n'
            "---\n\n"
            "# 1. Código y Figura {#C1}\n\n"
            "````markdown\n"
            "Bloque externo:\n"
            "```python\n"
            'print("hola")\n'
            "```\n"
            "````\n\n"
            "![Terminal verificando TLS 1.3 con estado [PROD].](capturas/term.png)\n"
        )
        doc_ir = ir_documento.parsear_markdown(md)
        codigos = [b for b in doc_ir.bloques if isinstance(b, ir_documento.CodigoIR)]
        figuras = [b for b in doc_ir.bloques if isinstance(b, ir_documento.FiguraIR)]
        self.assertEqual(len(codigos), 1)
        self.assertIn("```python", codigos[0].codigo)
        self.assertEqual(len(figuras), 1)
        self.assertEqual(figuras[0].ruta, "capturas/term.png")
        self.assertIn("[PROD]", figuras[0].alt)

    def test_comprobar_no_falso_positivo_ruta_windows_y_reconoce_van_der(self) -> None:
        # Ruta Windows con \prod no debe disparar _PATRON_LATEX; comando LaTeX aislado sí
        self.assertIsNone(comprobar._PATRON_LATEX.search(r"Ruta de despliegue: C:\ruta\prod\cert.pem"))
        self.assertIsNotNone(comprobar._PATRON_LATEX.search(r"Fórmula sin normalizar: \prod_{i=1}^n x_i"))

        # Apellido compuesto con partícula "Van der" reconocido en cita narrativa
        citas_halladas = list(comprobar._citas("Según Van der Berg (2023), el protocolo converge."))
        self.assertIn(("Van der Berg", "2023"), citas_halladas)

    def test_documento_extremo_multi_motor_docx_latex_typst_audita_ok(self) -> None:
        md = (
            "---\n"
            'titulo: "Evaluación Formal de Resiliencia 100% en Arquitecturas Zero-Trust & mTLS [v2.0]"\n'
            'modalidad: "grupal"\n'
            'grupo: "Grupo 7"\n'
            'integrantes: ["María De la Cruz", "Klara Van der Berg"]\n'
            'resumen: \'Análisis con ruta C:\\ruta\\prod, costo $100 y estado [OK] // seguro.\'\n'
            "transversales: [C3]\n"
            "referencias:\n"
            "  - clave: vanderberg2023\n"
            '    autores: ["Van der Berg, K."]\n'
            "    anio: 2023\n"
            '    titulo: "Zero-Trust 50% & #1 Proofs"\n'
            '    fuente: "ACM CCS"\n'
            '    url: "https://DOI.ORG/10.1145/3576915.3623001"\n'
            "---\n\n"
            "# 1. Modelo Matemático {#C1}\n\n"
            "Como demuestra @vanderberg2023, la cota en `C:\\ruta\\prod` cumple el umbral [@vanderberg2023].\n\n"
            "$$\n"
            r"\forall x \in \mathcal{S} : \text{Latencia}_{\max}(x) \leq \log_2(1 + \sqrt{n})"
            "\n$$ {leyenda=\"Ecuación 1.\"}\n\n"
            "# 2. Código Anidado {#C2}\n\n"
            "````markdown\n"
            "```python\n"
            'print("100% & #1 [OK]")\n'
            "```\n"
            "````\n\n"
            "# Referencias {#C3}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp) / "P9_Estres"
            carpeta.mkdir()
            (carpeta / "TAREA.md").write_text(
                "# P9 — Estres\n\n- **Modalidad:** Grupal\n- **Grupo:** Grupo 7\n"
                "- **Integrantes:** María De la Cruz, Klara Van der Berg\n\n"
                "## Rúbrica\n\n| ID | Criterio | Puntaje | Dónde se cumple |\n|---|---|---|---|\n"
                "| C1 | Modelo matemático | 40 | |\n"
                "| C2 | Código anidado | 40 | |\n"
                "| C3 | Referencias | 20 | |\n",
                encoding="utf-8",
            )
            md_path = carpeta / "documento.md"
            md_path.write_text(md, encoding="utf-8", newline="\n")
            doc_ir = ir_documento.parsear_archivo_markdown(md_path)

            out_docx = carpeta / "out.docx"
            markdown_docx.compilar_ir_a_docx(doc_ir, salida=out_docx, tema="apa7", estilo_citas="apa7", tarea=carpeta)
            inf_docx = comprobar.comprobar(carpeta, out_docx)
            self.assertTrue(inf_docx.ok, f"Errores en DOCX: {inf_docx.errores}")

            res_tex = backend_latex.compilar_ir_a_latex(
                doc_ir, salida=carpeta / "out.tex", tema="paper", estilo_citas="ieee", compilar_pdf=False, tarea=carpeta
            )
            inf_tex = comprobar.comprobar_ir(carpeta, doc_ir, artefacto=res_tex.ruta_tex)
            self.assertTrue(inf_tex.ok, f"Errores en LaTeX: {inf_tex.errores}")

            res_typ = backend_typst.compilar_ir_a_typst(
                doc_ir, salida=carpeta / "out.typ", tema="ieee", estilo_citas="vancouver", compilar_pdf=False, tarea=carpeta
            )
            inf_typ = comprobar.comprobar_ir(carpeta, doc_ir, artefacto=res_typ.ruta_typ)
            self.assertTrue(inf_typ.ok, f"Errores en Typst: {inf_typ.errores}")


if __name__ == "__main__":
    unittest.main()
