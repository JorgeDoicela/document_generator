# -*- coding: utf-8 -*-
"""Pruebas unitarias de la Representación Intermedia (IR) y backends LaTeX / Typst."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from plantillas import backend_latex, backend_typst, ir_documento

MD_CIENTIFICO = """---
titulo: "Arquitectura Multi-Backend de Compilación Documental"
materia: "Ingeniería de Software"
institucion: "Laboratorio de Investigación"
integrantes: ["Ana Pérez", "Luis Gómez"]
fecha: "2026"
tema: paper
citas: apa7
resumen: "Evaluación de una arquitectura de compilador en dos fases hacia WordML, LaTeX y Typst."
palabras_clave: ["compiladores", "LaTeX", "Typst", "OpenXML"]
enlaces: ["GitHub: github.com/ejemplo/repo", "Web: ejemplo.org"]
contacto: "ana@ejemplo.org"
transversales: [C3]
referencias:
  - clave: knuth1984
    autores: ["Knuth, D. E."]
    anio: 1984
    titulo: "The TeXbook"
    fuente: "Addison-Wesley"
  - clave: vaswani2017
    autores: ["Vaswani, A.", "Shazeer, N.", "Parmar, N."]
    anio: 2017
    titulo: "Attention Is All You Need"
    fuente: "NeurIPS"
    tipo: articulo
    url: "https://doi.org/10.48550/arXiv.1706.03762"
---

# 1. Introducción {#C1}

Este artículo presenta el análisis formal con **énfasis** y *cursiva* [@knuth1984].
Como demuestra @vaswani2017, la arquitectura modular mejora la escalabilidad.

> **Hipótesis:** Un IR tipado evita duplicar parsers entre motores.

$$
\\begin{align}
\\mathcal{L}(\\theta) &= \\sum_{i=1}^{N} \\frac{\\alpha_i}{\\sqrt{d_k}}
\\end{align}
$$
<!-- leyenda: Ecuación 1. Función objetivo en LaTeX nativo. -->

<!--
Comentario HTML multilínea
que debe ser ignorado por el parser.
-->

# 2. Comparativa de Motores {#C2}

| Motor | Salida | Uso Principal |
|---|---|---|
| WordML | `.docx` | Entregables editables |
| LaTeX | `.tex` | Publicación arXiv / IEEE |
| Typst | `.typ` | Compilación PDF instantánea |

- Primer beneficio clave.
- Segundo beneficio clave.

1. Paso uno.
2. Paso dos.

```python
print("hola mundo")
```
"""


class TestIRDocumento(unittest.TestCase):
    def test_parsear_markdown_genera_nodos_tipados_completos(self) -> None:
        doc_ir = ir_documento.parsear_markdown(MD_CIENTIFICO)
        self.assertEqual(doc_ir.titulo, "Arquitectura Multi-Backend de Compilación Documental")
        self.assertEqual(len(doc_ir.referencias), 2)
        self.assertEqual(doc_ir.transversales, ["C3"])

        encabezados = [b for b in doc_ir.bloques if isinstance(b, ir_documento.EncabezadoIR)]
        self.assertEqual(len(encabezados), 2)
        self.assertEqual(encabezados[0].criterios, ["C1"])
        self.assertEqual(encabezados[1].criterios, ["C2"])

        ecuaciones = [b for b in doc_ir.bloques if isinstance(b, ir_documento.EcuacionIR)]
        self.assertEqual(len(ecuaciones), 1)
        self.assertIn(r"\begin{align}", ecuaciones[0].expresion)
        self.assertIn("Ecuación 1", ecuaciones[0].leyenda)

        tablas = [b for b in doc_ir.bloques if isinstance(b, ir_documento.TablaIR)]
        self.assertEqual(len(tablas), 1)
        self.assertEqual(len(tablas[0].filas), 3)

        # El comentario HTML multilínea no debe aparecer como párrafo
        parrafos = [b.texto for b in doc_ir.bloques if isinstance(b, ir_documento.ParrafoIR)]
        self.assertFalse(any("Comentario HTML multilínea" in p for p in parrafos))


class TestBackendLatex(unittest.TestCase):
    def test_renderizar_latex_paper_y_bibtex_nativo(self) -> None:
        doc_ir = ir_documento.parsear_markdown(MD_CIENTIFICO)
        tex, bib = backend_latex.renderizar_latex(doc_ir, tema="paper", estilo_citas="apa7")

        self.assertIn(r"\documentclass[11pt,a4paper]{article}", tex)
        self.assertIn(r"\usepackage{XCharter}", tex)
        self.assertIn(r"\usepackage{booktabs}", tex)
        self.assertIn(r"\citep{knuth1984}", tex)
        self.assertIn(r"\citet{vaswani2017}", tex)
        # Preserva LaTeX matemático nativo intacto
        self.assertIn(r"\begin{align}", tex)
        self.assertIn(r"\frac{\alpha_i}{\sqrt{d_k}}", tex)
        self.assertIn("github.com/ejemplo/repo", tex)
        self.assertIn("ana@ejemplo.org", tex)

        self.assertIn("@book{knuth1984,", bib)
        self.assertIn("@article{vaswani2017,", bib)
        self.assertIn("doi = {10.48550/arXiv.1706.03762}", bib)

    def test_renderizar_latex_ieee_dos_columnas_y_exportacion_sin_pdf(self) -> None:
        doc_ir = ir_documento.parsear_markdown(MD_CIENTIFICO)
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "articulo.tex"
            res = backend_latex.compilar_ir_a_latex(
                doc_ir, salida=salida, tema="ieee", estilo_citas="ieee", compilar_pdf=False
            )
            self.assertTrue(res.ruta_tex.is_file())
            self.assertIsNotNone(res.ruta_bib)
            assert res.ruta_bib is not None
            self.assertTrue(res.ruta_bib.is_file())
            tex = res.ruta_tex.read_text(encoding="utf-8")
            self.assertIn("twocolumn", tex)
            self.assertIn(r"\cite{knuth1984}", tex)


class TestBackendTypst(unittest.TestCase):
    def test_renderizar_typst_paper_y_ieee(self) -> None:
        doc_ir = ir_documento.parsear_markdown(MD_CIENTIFICO)
        typ, bib = backend_typst.renderizar_typst(doc_ir, tema="paper", estilo_citas="apa7")

        self.assertIn('paper: "a4"', typ)
        self.assertIn("@knuth1984", typ)
        self.assertIn('#cite(<vaswani2017>, form: "prose")', typ)
        self.assertIn("#table(", typ)
        self.assertIn("github.com/ejemplo/repo", typ)
        self.assertIn(r"ana\@ejemplo.org", typ)
        self.assertIn('#bibliography("referencias.bib"', typ)
        self.assertIn("@book{knuth1984,", bib)
        # No debe filtrar entornos LaTeX crudos (\begin{align}) en math Typst
        self.assertNotIn(r"\begin{align}", typ)
        self.assertNotIn(r"\end{align}", typ)
        self.assertIn("sqrt(d_k)", typ)

        typ_2c, _ = backend_typst.renderizar_typst(doc_ir, tema="ieee", estilo_citas="ieee")
        self.assertIn("columns: 2", typ_2c)
        self.assertIn('style: "ieee"', typ_2c)

    def test_exportar_typst_sin_pdf(self) -> None:
        doc_ir = ir_documento.parsear_markdown(MD_CIENTIFICO)
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "preprint.typ"
            res = backend_typst.compilar_ir_a_typst(doc_ir, salida=salida, compilar_pdf=False)
            self.assertTrue(res.ruta_typ.is_file())
            self.assertIsNotNone(res.ruta_bib)
            assert res.ruta_bib is not None
            self.assertTrue(res.ruta_bib.is_file())


class TestAuditoriaYCitasEnIR(unittest.TestCase):
    def _crear_tarea_tmp(self, raiz: Path, md: str) -> Path:
        (raiz / "TAREA.md").write_text(
            "# TAREA — Demo IR\n\n"
            "- **Estado:** pendiente\n\n"
            "## Rúbrica\n\n"
            "| ID | Criterio | Puntaje | Dónde se cumple |\n"
            "|---|---|---|---|\n"
            "| C1 | Introducción y planteamiento | 4 | |\n"
            "| C2 | Comparativa de motores | 4 | |\n"
            "| C3 | Rigor transversal | 2 | |\n",
            encoding="utf-8",
        )
        ruta_md = raiz / "documento.md"
        ruta_md.write_text(md, encoding="utf-8")
        return ruta_md

    def test_comprobar_ir_cubre_rubrica_y_detecta_pendientes_y_huerfanas(self) -> None:
        from plantillas import comprobar

        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            self._crear_tarea_tmp(carpeta, MD_CIENTIFICO)
            doc_ir = ir_documento.parsear_markdown(MD_CIENTIFICO)
            inf = comprobar.comprobar_ir(carpeta, doc_ir, artefacto=carpeta / "out.tex")

            self.assertTrue(inf.ok, f"Errores inesperados: {inf.errores}")
            self.assertEqual(inf.puntos, (10.0, 10.0))
            self.assertEqual(len(inf.analisis.citas) if inf.analisis else 0, 2)

            # Ahora inyectar pendiente (TODO) y cita huérfana [@fantasma]
            md_roto = MD_CIENTIFICO + "\n\nTODO: completar sección con [@fantasma].\n"
            doc_roto = ir_documento.parsear_markdown(md_roto)
            inf_roto = comprobar.comprobar_ir(carpeta, doc_roto, artefacto=carpeta / "out.typ")
            self.assertFalse(inf_roto.ok)
            self.assertTrue(any("TODO" in e for e in inf_roto.errores))
            self.assertTrue(any("@fantasma" in e for e in inf_roto.errores))

    def test_verificar_ir_con_fetcher_inyectado(self) -> None:
        import json

        from plantillas import verificador_citas

        doc_ir = ir_documento.parsear_markdown(MD_CIENTIFICO)

        def fetcher_simulado(
            url: str, _metodo: str, _timeout: float
        ) -> verificador_citas.RespuestaHTTP:
            if "api.crossref.org/works/10.48550" in url:
                payload = {
                    "message": {
                        "title": ["Attention Is All You Need"],
                        "author": [{"family": "Vaswani"}],
                        "issued": {"date-parts": [[2017]]},
                    }
                }
                return verificador_citas.RespuestaHTTP(
                    status=200, cuerpo=json.dumps(payload), url_final=url
                )
            if "api.openalex.org" in url:
                payload = {
                    "results": [
                        {
                            "title": "The TeXbook",
                            "publication_year": 1984,
                            "authorships": [{"author": {"display_name": "Donald E. Knuth"}}],
                        }
                    ]
                }
                return verificador_citas.RespuestaHTTP(
                    status=200, cuerpo=json.dumps(payload), url_final=url
                )
            return verificador_citas.RespuestaHTTP(status=404, url_final=url)

        informe = verificador_citas.verificar_ir(doc_ir, fetcher=fetcher_simulado)
        self.assertTrue(informe.ok, f"Errores: {informe.errores}")
        self.assertEqual(len(informe.resultados), 2)
        self.assertTrue(all(r.estado == "verificada" for r in informe.resultados))

    def test_cli_compilar_latex_y_typst_audita_tarea(self) -> None:
        import sys
        from unittest import mock

        from plantillas import tareas

        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            ruta_md = self._crear_tarea_tmp(carpeta, MD_CIENTIFICO)

            with mock.patch.object(
                sys, "argv", ["tareas", "compilar", str(ruta_md), "--motor", "latex", "--sin-pdf"]
            ):
                with self.assertRaises(SystemExit) as cm_tex:
                    tareas.main()
            self.assertEqual(cm_tex.exception.code, 0)
            self.assertTrue((carpeta / "documento.tex").is_file())
            tarea_txt = (carpeta / "TAREA.md").read_text(encoding="utf-8")
            self.assertIn("1. Introducción", tarea_txt)
            self.assertIn("todo el documento", tarea_txt)

            with mock.patch.object(
                sys, "argv", ["tareas", "compilar", str(ruta_md), "--motor", "typst", "--sin-pdf"]
            ):
                with self.assertRaises(SystemExit) as cm_typ:
                    tareas.main()
            self.assertEqual(cm_typ.exception.code, 0)
            self.assertTrue((carpeta / "documento.typ").is_file())

    def test_ciclo_vida_completo_latex_sin_docx_comprobar_auditar_marcar(self) -> None:
        from plantillas import comprobar, ficha

        with tempfile.TemporaryDirectory() as tmp:
            materias = Path(tmp) / "materias"
            materia = materias / "ia"
            carpeta = materia / "P1_Paper_IR"
            carpeta.mkdir(parents=True)
            (materia / "MATERIA.md").write_text(
                "# Inteligencia Artificial\n\n| Carpeta | Entrega | Estado |\n|---|---|---|\n"
                "| `P1_Paper_IR` | P1 — Paper IR | pendiente |\n",
                encoding="utf-8",
            )
            ruta_md = self._crear_tarea_tmp(carpeta, MD_CIENTIFICO)
            doc_ir = ir_documento.parsear_archivo_markdown(ruta_md)
            backend_latex.compilar_ir_a_latex(doc_ir, salida=carpeta / "documento.tex", compilar_pdf=False)

            # Sin ningún .docx en la carpeta: comprobar(), buscar_artefacto() y auditar_todo() deben funcionar
            self.assertIsNone(comprobar.buscar_docx(carpeta))
            artefacto = comprobar.buscar_artefacto(carpeta)
            self.assertIsNotNone(artefacto)
            assert artefacto is not None
            self.assertEqual(artefacto.suffix, ".tex")

            inf = comprobar.comprobar(carpeta)
            self.assertTrue(inf.ok, f"Errores inesperados: {inf.errores}")
            self.assertEqual(inf.puntos, (10.0, 10.0))

            resultados = comprobar.auditar_todo(materias)
            self.assertEqual(len(resultados), 1)
            self.assertTrue(resultados[0][1].ok)

            # Marcar como lista vía cmd_marcar debe pasar sin --forzar (internamente usa comprobar())
            import argparse

            from plantillas.cli import comandos_gestion

            args_marcar = argparse.Namespace(tarea=str(carpeta), estado="lista", forzar=False)
            comandos_gestion.cmd_marcar(args_marcar, lambda _: carpeta, lambda p: p.name)
            self.assertEqual(ficha.leer_tarea(carpeta).estado, "lista")

    def test_typst_math_escapa_text_y_compila_pdf_real_si_instalado(self) -> None:
        from plantillas import plataforma

        expr = r"\forall c \in \mathcal{R}, \quad \text{Cobertura}(c) = \operatorname{argmax}_i \frac{x_i}{N}"
        typ_math = backend_typst._latex_math_a_typst(expr)
        self.assertIn('"Cobertura"', typ_math)
        self.assertIn('op("argmax")', typ_math)
        self.assertNotIn(r"\text{", typ_math)

        if plataforma.buscar_typst() is not None:
            md_con_text = MD_CIENTIFICO + "\n\n$$\n" + expr + "\n$$\n"
            doc_ir = ir_documento.parsear_markdown(md_con_text)
            with tempfile.TemporaryDirectory() as tmp:
                res = backend_typst.compilar_ir_a_typst(
                    doc_ir, salida=Path(tmp) / "real.typ", tema="paper", compilar_pdf=True
                )
                self.assertIsNone(res.error_compilacion, f"Error Typst: {res.error_compilacion}")
                self.assertIsNotNone(res.ruta_pdf)
                assert res.ruta_pdf is not None
                self.assertTrue(res.ruta_pdf.is_file())
                self.assertTrue(res.ruta_pdf.read_bytes().startswith(b"%PDF-"))

    def test_latex_fallback_en_cadena_cuando_falla_primer_compilador(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            tex = Path(tmp) / "paper.tex"
            tex.write_text(r"\documentclass{article}\begin{document}Hola\end{document}", encoding="utf-8")
            pdf_esperado = tex.with_suffix(".pdf")

            def _ejecutar_simulado(
                nombre: str, _bin: str, _ruta: Path, *, timeout: int = 120
            ) -> tuple[Path | None, str | None]:
                if nombre == "tectonic":
                    return None, "tectonic sin red"
                pdf_esperado.write_bytes(b"%PDF-1.4\n")
                return pdf_esperado, None

            with (
                mock.patch.object(
                    backend_latex.plataforma,
                    "listar_compiladores_latex",
                    return_value=[("tectonic", "/fake/tectonic"), ("xelatex", "/fake/xelatex")],
                ),
                mock.patch.object(
                    backend_latex, "_ejecutar_compilador_latex", side_effect=_ejecutar_simulado
                ),
            ):
                pdf, motor, err = backend_latex.compilar_pdf_latex(tex)
            self.assertIsNone(err)
            self.assertEqual(motor, "xelatex")
            self.assertEqual(pdf, pdf_esperado)

    def test_escape_latex_sin_doble_escape_y_escape_typst_y_bibtex(self) -> None:
        # LaTeX: barra invertida no debe corromperse en \textbackslash\{\}
        esc_tex = backend_latex.escapar_latex(r"C:\ruta\100%_{a}")
        self.assertIn(r"\textbackslash{}", esc_tex)
        self.assertNotIn(r"\textbackslash\{\}", esc_tex)
        self.assertIn(r"\%", esc_tex)
        self.assertIn(r"\_", esc_tex)

        # Typst: escapa corchetes, virgulilla y secuencias de comentario
        esc_typ = backend_typst.escapar_typst("dato [1] ~ // comentario /* bloque */")
        self.assertIn(r"\[1\]", esc_typ)
        self.assertIn(r"\~", esc_typ)
        self.assertIn(r"\//", esc_typ)
        self.assertIn(r"\/\*", esc_typ)

        # BibTeX: DOI.ORG en mayúsculas sin IndexError y escape de %, &, #
        ref = ir_documento.ReferenciaIR(
            clave="test2026",
            tipo="articulo",
            autores=["Perez, A. & Gomez, L."],
            anio="2026",
            titulo="Mejora del 50% en #1",
            fuente="Journal & Review",
            url="https://DOI.ORG/10.1000/ABC-1",
        )
        bib = ir_documento.generar_bibtex([ref])
        self.assertIn("doi = {10.1000/ABC-1},", bib)
        self.assertIn(r"50\%", bib)
        self.assertIn(r"\&", bib)
        self.assertIn(r"\#", bib)

        # Typst CodigoIR con triple backtick interno usa valla de 4 backticks y FiguraIR normaliza POSIX
        doc_ir = ir_documento.DocumentoIR(
            meta={"titulo": "Prueba Escape"},
            bloques=[
                ir_documento.CodigoIR(lenguaje="md", codigo="```python\nprint(1)\n```"),
                ir_documento.FiguraIR(numero=1, ruta=r"capturas\grafico.png", alt="Grafico", pie="Pie [1]"),
            ],
        )
        typ_out, _ = backend_typst.renderizar_typst(doc_ir, tema="paper")
        self.assertIn("````md\n```python", typ_out)
        self.assertIn('image("capturas/grafico.png"', typ_out)
        self.assertIn(r"Pie \[1\]", typ_out)

        tex_out, _ = backend_latex.renderizar_latex(doc_ir, tema="paper")
        self.assertIn(r"\includegraphics[width=0.88\linewidth]{capturas/grafico.png}", tex_out)


if __name__ == "__main__":
    unittest.main()
