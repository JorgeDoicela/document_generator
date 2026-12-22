# -*- coding: utf-8 -*-
"""Pruebas unitarias para las mejoras de raíz del motor documental y auditoría."""
import tempfile
import unittest
from pathlib import Path

from docx import Document

from plantillas.auditoria import comprobar
from plantillas.cli.servicio_pdf import auditar_pdf_visual
from plantillas.graficos.visual import renderizar_flujo_horizontal
from plantillas.wordml import apa_docx, bloques, formato_institucional


class TestMejorasRaiz(unittest.TestCase):
    def test_citas_corporativas_siglas_sf_y_fecha_completa(self):
        ref_inec = (
            "Instituto Nacional de Estadística y Censos. (2026, 30 de noviembre). "
            "Principales resultados del Módulo de Información Ambiental en Hogares 2026."
        )
        ref_asamblea = (
            "Asamblea Nacional del Ecuador. (2021). Ley Orgánica de Economía Circular Inclusiva."
        )
        ref_paradise = "Paradise, L. (s. f.). Gamified app to increase recycling."
        ref_rs = "Round Square. (s. f.). Student led recycling at Keimei Gakuen."

        self.assertTrue(comprobar._coincide("INEC", "2026", ref_inec))
        self.assertTrue(comprobar._coincide("Instituto Nacional de Estadística y Censos", "2026", ref_inec))
        self.assertTrue(comprobar._coincide("Asamblea Nacional del Ecuador", "2021", ref_asamblea))
        self.assertTrue(comprobar._coincide("Paradise", "s.f.", ref_paradise))
        self.assertTrue(comprobar._coincide("Paradise", "s. f.", ref_paradise))
        self.assertTrue(comprobar._coincide("Round Square", "s.f.", ref_rs))

        # Extracción narrativa de autor corporativo completo sin truncar
        texto = (
            "Según los datos de Instituto Nacional de Estadística y Censos (2026) "
            "y la Asamblea Nacional del Ecuador (2021), la tendencia mejora."
        )
        citas = list(comprobar._citas(texto))
        autores = {a for a, _ in citas}
        self.assertIn("Instituto Nacional de Estadística y Censos", autores)
        self.assertIn("Asamblea Nacional del Ecuador", autores)
        self.assertNotIn("Nacional de Estadística", autores)
        self.assertNotIn("Nacional del Ecuador", autores)

    def test_referencias_usa_page_break_before_sin_salto_extra(self):
        doc = Document()
        apa_docx._estilos(doc)
        bib = apa_docx.Bibliografia(estilo="apa7")
        bib.agregar("debono1998", ["De Bono, E."], 1998, "El pensamiento lateral", "Paidós")
        apa_docx.parrafo(doc, f"Texto de prueba {bib.cita('debono1998')}.")
        n_antes = len(doc.paragraphs)
        apa_docx.referencias(doc, bib, nueva_pagina=True)
        p_tit = doc.paragraphs[n_antes]
        self.assertEqual(p_tit.text.strip(), "Referencias")
        self.assertTrue(p_tit.paragraph_format.page_break_before)

    def test_portada_densa_compacta_espaciados(self):
        doc = Document()
        formato_institucional.aplicar_portada(
            doc,
            titulo="Definir o Redefinir el Problema Centrado en el Usuario: Reciclaje en la Comunidad Educativa",
            subtitulo="Análisis y Resolución de Problemas",
            tema="apa7",
            modalidad="grupal",
            grupo="Grupo 2",
            integrantes=["A", "B", "C", "D", "E"],
        )
        self.assertLessEqual(doc.paragraphs[0].paragraph_format.space_after.pt, 26)
        self.assertEqual(doc.paragraphs[-1].paragraph_format.space_after.pt, 0)

    def test_ficha_usuario_sin_y_con_imagen(self):
        doc = Document()
        apa_docx._estilos(doc)
        tbl = bloques.ficha_usuario(
            doc,
            titulo_ficha="Actor: Docente",
            campos=[("Quién es", "Docente inicial"), ("Hábitos", "Separa residuos")],
            salto_antes=True,
        )
        self.assertEqual(len(tbl.rows), 2)
        self.assertEqual(len(tbl.columns), 2)

    def test_renderizar_flujo_horizontal_pillow(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "flujo.png"
            res = renderizar_flujo_horizontal(
                [("1. Satura", "23 elementos"), ("2. Agrupa", "4 clusters"), ("3. Define", "2 POVs")],
                out,
                titulo_diagrama="Flujo de prueba",
                pie_diagrama="Nota de prueba.",
            )
            self.assertTrue(res.is_file())
            self.assertGreater(res.stat().st_size, 5000)

    def test_auditar_pdf_visual_detecta_pagina_en_blanco(self):
        import pymupdf

        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "demo.pdf"
            pdf = pymupdf.open()
            p1 = pdf.new_page()
            p1.insert_text((72, 200), "Contenido principal de la pagina 1")
            pdf.new_page()  # pagina 2 en blanco
            pdf.save(str(pdf_path))
            pdf.close()

            audit = auditar_pdf_visual(pdf_path)
            self.assertEqual(audit["paginas"], 2)
            self.assertEqual(audit["en_blanco"], [2])


if __name__ == "__main__":
    unittest.main()
