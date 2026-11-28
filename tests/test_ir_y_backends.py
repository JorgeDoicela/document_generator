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


if __name__ == "__main__":
    unittest.main()
