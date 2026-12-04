# -*- coding: utf-8 -*-
"""Pruebas unitarias para temas configurables, motores multi-propósito, bloques y ejemplo reproducible."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from plantillas import (
    bloques,
    comprobar,
    config,
    extractor_tema,
    motor_base,
    omml,
    plataforma,
    temas,
)
from plantillas import formato_institucional as inst

RAIZ = Path(__file__).resolve().parents[2]


def _tema_custom_demo() -> temas.TemaDocumental:
    return temas.TemaDocumental(
        nombre="custom_demo",
        descripcion="Tema personalizado de prueba (Calibri 10.5 pt, azul institucional).",
        fuente="Calibri",
        tamano_cuerpo=10.5,
        tamano_h1=14.0,
        tamano_h2=12.0,
        tamano_h3=11.0,
        interlineado=1.15,
        espacio_despues=5.0,
        color_primario=(15, 76, 129),
        estilo_tabla="grid",
    )


class TestTemasDocumentales(unittest.TestCase):
    def test_presets_oficiales_apa7_y_paper_disponibles(self):
        self.assertEqual(list(temas.PRESETS.keys()), ["apa7", "paper"])
        self.assertIn("apa7", temas.listar_temas())
        self.assertIn("paper", temas.listar_temas())
        t = temas.cargar_tema("apa7")
        self.assertEqual(t.nombre, "apa7")
        self.assertEqual(t.fuente, "Times New Roman")
        self.assertEqual(t.interlineado, 2.0)

        tp = temas.cargar_tema("paper")
        self.assertEqual(tp.nombre, "paper")
        self.assertEqual(tp.fuente, "Georgia")
        self.assertEqual(tp.estilo_portada, "articulo")
        self.assertAlmostEqual(tp.ancho_pagina, 8.27, places=2)
        self.assertAlmostEqual(tp.alto_pagina, 11.69, places=2)
        self.assertEqual(temas.cargar_tema("arxiv").nombre, "paper")
        self.assertEqual(temas.cargar_tema("preprint").nombre, "paper")

    def test_preset_paper_cabecera_directa_a4_sin_portada_aparte(self):
        doc = inst.nuevo_documento_tematico(
            titulo="Dream-RSI: Recursive Self-Improvement",
            subtitulo="Inteligencia Artificial",
            tema="paper",
            institucion="Laboratorio de Investigación",
            integrantes=["Ana Pérez", "Carlos Ruiz"],
            resumen="Resumen técnico del artículo científico en página 1.",
            palabras_clave=["IA", "Preprint", "A4"],
        )
        inst.titulo_seccion(doc, "1. Introducción", nivel=1, criterios="C1")
        inst.parrafo(doc, "Cuerpo del artículo comenzando directamente en la primera página.")

        sec = doc.sections[0]
        self.assertAlmostEqual(sec.page_width.inches, 8.27, places=2)
        self.assertAlmostEqual(sec.page_height.inches, 11.69, places=2)
        self.assertTrue(sec.different_first_page_header_footer)
        self.assertIn("Dream-RSI", sec.header.paragraphs[0].text)
        self.assertIn("pBdr", sec.header.paragraphs[0]._p.xml)
        # No debe insertar salto de página después del encabezado del artículo
        xml_body = doc.element.body.xml
        self.assertNotIn('w:type="page"', xml_body)
        # Debe incluir resumen y título en página 1
        textos = [p.text for p in doc.paragraphs if p.text.strip()]
        self.assertEqual(textos[0], "Dream-RSI: Recursive Self-Improvement")
        self.assertTrue(any("Resumen técnico" in x for x in textos))

    def test_exportar_y_cargar_tema_json_personalizado(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "mi_uni"
            archivo = temas.exportar_molde_tema(destino, nombre="mi_uni", base="apa7")
            self.assertTrue(archivo.is_file())
            cargado = temas.cargar_tema(archivo)
            self.assertEqual(cargado.nombre, "mi_uni")
            self.assertEqual(cargado.fuente, "Times New Roman")
            self.assertEqual(cargado.color_primario, (0, 0, 0))

    def test_tema_inexistente_lanza_error(self):
        with self.assertRaises(ValueError):
            temas.cargar_tema("tema_que_no_existe_xyz")


class TestMotoresMultiProposito(unittest.TestCase):
    def test_motores_registrados_cumplen_protocolo(self):
        self.assertEqual(motor_base.motores_disponibles(), ["apa7", "institucional"])
        for clave in ("apa7", "institucional"):
            cls = motor_base.obtener_motor(clave)
            self.assertIsNotNone(cls, f"Motor {clave} no registrado")
            instancia = cls()
            self.assertIsInstance(instancia, motor_base.BaseDocumentEngine)

    def test_apa7_estandar_editorial_us_letter_encabezados_y_paginacion(self):
        from docx.oxml.ns import qn
        from docx.shared import Inches, Pt

        from plantillas import apa_docx

        with tempfile.TemporaryDirectory() as tmp:
            env_tmp = Path(tmp) / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ana Perez"\nINSTITUCION="Universidad Ejemplo"\n'
                'CARRERA="Software"\nSUFIJO_ARCHIVOS="Perez_Ana"\n',
                encoding="utf-8",
            )
            with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(apa_docx, "_config", None):
                doc, _fig, _tab = apa_docx.nuevo_documento(
                    titulo="Ensayo APA 7",
                    materia="Metodología",
                    salida=Path(tmp) / "apa.docx",
                    formato="apa7",
                )
            sec = doc.sections[0]
            self.assertAlmostEqual(sec.page_width.inches, 8.5, places=2)
            self.assertAlmostEqual(sec.page_height.inches, 11.0, places=2)
            self.assertAlmostEqual(sec.top_margin.inches, 1.0, places=2)
            self.assertAlmostEqual(sec.header_distance.inches, 0.5, places=2)
            self.assertFalse(sec.different_first_page_header_footer)
            self.assertEqual(doc.styles["Heading 1"].paragraph_format.space_before, Pt(0))
            self.assertTrue(doc.styles["Normal"].paragraph_format.widow_control)
            hdr_runs = sec.header.paragraphs[0].runs
            self.assertTrue(hdr_runs)
            self.assertEqual(hdr_runs[0].font.name, "Times New Roman")
            self.assertEqual(hdr_runs[0].font.size, Pt(12))
            self.assertIsNotNone(hdr_runs[0]._element.find(f".//{qn('w:rFonts')}"))
            self.assertEqual(Inches(1), sec.left_margin)

    def test_documento_tematico_con_resumen_toc_y_codigo_inline(self):
        doc = inst.nuevo_documento_tematico(
            titulo="Especificación de Arquitectura",
            subtitulo="RFC-001",
            tema=_tema_custom_demo(),
            integrantes=["Ana Perez"],
            incluir_indice=True,
        )
        bloques.resumen_ejecutivo(
            doc,
            "Resumen de prueba con `codigo_inline` y **negrita**.",
            palabras_clave=["Arquitectura", "OpenXML"],
        )
        inst.titulo_seccion(doc, "1. Introducción", nivel=1, criterios="C1")
        inst.parrafo(doc, "Uso de `pip install -e .` en entorno local.")
        omml.formula_bloque(doc, r"\forall x \in A : x \geq 0", "Ecuación 1.")
        inst.marcar_transversal(doc, "C2")

        xml = doc.element.xml
        self.assertIn("TOC", xml)
        self.assertIn("rubrica_C1", xml)
        self.assertIn("rubrica_C2_todo", xml)
        self.assertIn("oMathPara", xml)
        self.assertNotIn("`", "\n".join(p.text for p in doc.paragraphs))

    def test_portada_renderiza_banner_inferior_desde_json(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp) / "tema_con_banner"
            tdir.mkdir()
            img_path = tdir / "banner.png"
            Image.new("RGB", (200, 40), (30, 58, 138)).save(img_path)
            (tdir / "theme.json").write_text(
                '{"nombre": "demo_banner", "banner_inferior": "banner.png"}',
                encoding="utf-8",
            )
            doc = inst.nuevo_documento_tematico(
                titulo="Informe con Banner",
                tema=tdir / "theme.json",
                integrantes=["Ana Perez"],
            )
            self.assertIn("graphicData", doc.element.xml)

    def test_apa_nuevo_documento_respeta_estilos_de_tema_json(self):
        from docx.shared import RGBColor

        from plantillas import apa_docx

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp) / "tema_custom"
            tdir.mkdir()
            tjson = tdir / "theme.json"
            tjson.write_text(
                '{"nombre": "tema_custom", "fuente": "Calibri", "interlineado": 1.15, '
                '"color_primario": "#0F4C81"}',
                encoding="utf-8",
            )
            env_tmp = Path(tmp) / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ana Perez"\nINSTITUCION="Universidad Ejemplo"\n'
                'CARRERA="Software"\nSUFIJO_ARCHIVOS="Perez_Ana"\n',
                encoding="utf-8",
            )
            with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(apa_docx, "_config", None):
                doc, _fig, _tab = apa_docx.nuevo_documento(
                    titulo="Spec Tecnica",
                    materia="Arquitectura",
                    salida=Path(tmp) / "out.docx",
                    formato=str(tjson),
                    indice=True,
                )
                p = apa_docx.parrafo(doc, "Texto con `codigo_inline` en tema personalizado.")
            self.assertEqual(doc.styles["Normal"].font.name, "Calibri")
            self.assertEqual(doc.styles["Heading 1"].font.color.rgb, RGBColor(15, 76, 129))
            self.assertEqual(p.runs[0].font.name, "Calibri")
            self.assertEqual(p.paragraph_format.line_spacing, 1.15)
            self.assertIn("TOC", doc.element.xml)
            self.assertNotIn("`", p.text)

    def test_apa_nuevo_documento_respeta_tema_defecto_de_env_y_all_exports(self):
        from plantillas import apa_docx

        for simbolo in (
            "enunciado_formal",
            "formula_bloque",
            "codigo_bloque",
            "caja_captura_evidencia",
            "resumen_ejecutivo",
            "insertar_indice_automatico",
            "nuevo_documento_tematico",
        ):
            self.assertIn(simbolo, apa_docx.__all__)
            self.assertTrue(hasattr(apa_docx, simbolo))

        with tempfile.TemporaryDirectory() as tmp:
            tjson = Path(tmp) / "mi_tema.json"
            tjson.write_text('{"nombre": "mi_tema", "fuente": "Arial", "interlineado": 1.2}', encoding="utf-8")
            env_tmp = Path(tmp) / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ana Perez"\nINSTITUCION="Universidad Ejemplo"\n'
                'CARRERA="Software"\nSUFIJO_ARCHIVOS="Perez_Ana"\n'
                f'TEMA_DEFECTO="{tjson.as_posix()}"\n',
                encoding="utf-8",
            )
            with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(apa_docx, "_config", None):
                doc, _fig, _tab = apa_docx.nuevo_documento(
                    titulo="Reporte Personalizado",
                    materia="Estrategia",
                    salida=Path(tmp) / "exec.docx",
                )
            self.assertEqual(doc.styles["Normal"].font.name, "Arial")
            self.assertEqual(doc.styles["Normal"].paragraph_format.line_spacing, 1.2)

    def test_exportar_molde_con_alias_paper_preserva_geometria_y_portada(self):
        import json

        with tempfile.TemporaryDirectory() as tmp:
            archivo = temas.exportar_molde_tema(Path(tmp) / "mi_arxiv", nombre="mi_arxiv", base="arxiv")
            datos = json.loads(archivo.read_text(encoding="utf-8"))
            self.assertEqual(datos["hereda"], "paper")
            self.assertEqual(datos["estilo_portada"], "articulo")
            self.assertAlmostEqual(datos["ancho_pagina"], 8.27, places=2)
            self.assertAlmostEqual(datos["alto_pagina"], 11.69, places=2)

    def test_apa_extraer_tema_resuelve_alias_y_nuevo_documento_paper(self):
        from plantillas import apa_docx

        self.assertEqual(apa_docx._extraer_tema_de_texto("Formato: arxiv"), "paper")
        self.assertEqual(apa_docx._extraer_tema_de_texto("preprint científico"), "paper")
        with tempfile.TemporaryDirectory() as tmp:
            env_tmp = Path(tmp) / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ana Perez"\nINSTITUCION="Universidad Ejemplo"\n'
                'CARRERA="Software"\nSUFIJO_ARCHIVOS="Perez_Ana"\n',
                encoding="utf-8",
            )
            with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(apa_docx, "_config", None):
                doc, _fig, _tab = apa_docx.nuevo_documento(
                    titulo="Artículo de Prueba",
                    materia="Investigación",
                    salida=Path(tmp) / "paper.docx",
                    formato="arxiv",
                    resumen="Resumen de prueba en cabecera directa.",
                    palabras_clave=["IA", "Preprint"],
                )
            self.assertAlmostEqual(doc.sections[0].page_width.inches, 8.27, places=2)
            self.assertNotIn('w:type="page"', doc.element.xml)
            self.assertIn("Resumen de prueba en cabecera directa.", "\n".join(p.text for p in doc.paragraphs))

    def test_titulo_seccion_niveles_4_y_5_respetan_cursiva_y_tamano_cuerpo(self):
        doc = inst.nuevo_documento_tematico(titulo="Niveles", tema="paper", integrantes=["Ana"])
        p4 = inst.titulo_seccion(doc, "Subsección Nivel 4", nivel=4)
        p5 = inst.titulo_seccion(doc, "Subsección Nivel 5", nivel=5)
        self.assertFalse(bool(p4.runs[0].italic))
        self.assertEqual(p4.runs[0].font.size.pt, 11.0)
        self.assertTrue(bool(p5.runs[0].italic))
        self.assertEqual(p5.runs[0].font.size.pt, 11.0)


class TestOptInDescargasYFuentes(unittest.TestCase):
    def test_copiar_pdf_descargas_es_opt_in_por_defecto(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("COPIAR_PDF_DESCARGAS", None)
            with mock.patch.object(config, "ARCHIVO_ENV", Path("/no/existe/.env")):
                self.assertFalse(config.copiar_pdf_descargas_activo())

    def test_copiar_pdf_descargas_activable_por_entorno(self):
        with mock.patch.dict(os.environ, {"COPIAR_PDF_DESCARGAS": "true"}):
            self.assertTrue(config.copiar_pdf_descargas_activo())

    def test_resolver_fuente_sans_no_lanza_error(self):
        ruta = plataforma.resolver_fuente_sans(bold=False)
        self.assertTrue(ruta is None or ruta.is_file())


class TestEjemploReproducible(unittest.TestCase):
    def test_ejemplo_completo_genera_y_pasa_auditoria_sin_errores(self):
        script = RAIZ / "examples" / "ejemplo_completo" / "generar_documento.py"
        self.assertTrue(script.is_file())
        spec = importlib.util.spec_from_file_location("ejemplo_completo_mod", script)
        self.assertIsNotNone(spec)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "demo.docx"
            mod.construir_documento(salida=salida)
            self.assertTrue(salida.is_file())

            inf = comprobar.comprobar(script.parent, docx=salida)
            self.assertTrue(inf.ok, f"Errores inesperados en ejemplo: {inf.errores}")
            self.assertTrue(all(c.cubierto for c in inf.coberturas))
            self.assertEqual(len(inf.coberturas), 4)


class TestExtractorTema(unittest.TestCase):
    def test_extraer_tema_completo_y_roundtrip(self):
        from docx import Document
        from docx.shared import Inches, Pt, RGBColor
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            img_hdr = tmp_p / "hdr.png"
            img_logo = tmp_p / "logo.png"
            img_ban = tmp_p / "ban.png"
            Image.new("RGB", (120, 30), (180, 30, 30)).save(img_hdr)
            Image.new("RGB", (80, 80), (20, 60, 120)).save(img_logo)
            Image.new("RGB", (320, 50), (180, 30, 30)).save(img_ban)

            src_docx = tmp_p / "plantilla_universidad.docx"
            doc = Document()
            sec = doc.sections[0]
            sec.top_margin = Inches(0.75)
            sec.left_margin = Inches(1.1)
            sec.header.paragraphs[0].add_run().add_picture(str(img_hdr), width=Inches(1.0))

            p_logo = doc.add_paragraph()
            p_logo.add_run().add_picture(str(img_logo), width=Inches(1.0))
            p_tit = doc.add_paragraph(style="Heading 1")
            r_tit = p_tit.add_run("Plantilla Oficial")
            r_tit.font.name = "Georgia"
            r_tit.font.size = Pt(16)
            r_tit.font.color.rgb = RGBColor(180, 30, 30)
            p_ban = doc.add_paragraph()
            p_ban.add_run().add_picture(str(img_ban), width=Inches(4.0))
            doc.add_page_break()

            p_body = doc.add_paragraph()
            r_body = p_body.add_run("Texto de cuerpo de ejemplo para inferencia tipográfica automática.")
            r_body.font.name = "Georgia"
            r_body.font.size = Pt(10.5)

            bloques.tabla_academica(doc, ["Col1", "Col2"], [["A", "B"]], estilo="grid")
            doc.save(str(src_docx))

            destino = tmp_p / "tema_extraido"
            res = extractor_tema.extraer_tema_desde_docx(
                src_docx, nombre="uni-demo", destino=destino
            )
            self.assertTrue(res.ruta_json.is_file())
            self.assertEqual(res.tema.nombre, "uni-demo")
            self.assertEqual(res.tema.fuente, "Georgia")
            self.assertEqual(res.tema.tamano_cuerpo, 10.5)
            self.assertEqual(res.tema.margen_sup, 0.75)
            self.assertEqual(res.tema.margen_izq, 1.1)
            self.assertEqual(res.tema.color_primario, (180, 30, 30))
            self.assertEqual(res.tema.estilo_tabla, "grid")
            self.assertIsNotNone(res.tema.imagen_encabezado)
            self.assertIsNotNone(res.tema.logo_portada)
            self.assertIsNotNone(res.tema.banner_inferior)
            self.assertEqual(len(res.imagenes_extraidas), 3)

            # Roundtrip: generar un documento nuevo usando el theme.json extraído
            doc_nuevo = inst.nuevo_documento_tematico(
                titulo="Documento Replicado",
                tema=res.ruta_json,
                integrantes=["Ana Perez"],
            )
            self.assertIn("graphicData", doc_nuevo.element.xml)

    def test_extraer_tema_inexistente_lanza_error(self):
        with self.assertRaises(FileNotFoundError):
            extractor_tema.extraer_tema_desde_docx("/no/existe/plantilla.docx")

    def test_extraer_tema_logo_en_tabla_y_pie_pagina(self):
        from docx import Document
        from docx.shared import Inches
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            img_logo = tmp_p / "logo_tbl.png"
            Image.new("RGB", (90, 90), (20, 60, 120)).save(img_logo)

            src_docx = tmp_p / "plantilla_tabla.docx"
            doc = Document()
            doc.sections[0].footer.paragraphs[0].add_run("Documento Confidencial")
            tbl = doc.add_table(rows=1, cols=1)
            tbl.rows[0].cells[0].paragraphs[0].add_run().add_picture(str(img_logo), width=Inches(1.0))
            doc.add_page_break()
            p = doc.add_paragraph("Cuerpo principal")
            p.paragraph_format.line_spacing = 1.5
            doc.save(str(src_docx))

            res = extractor_tema.extraer_tema_desde_docx(
                src_docx, nombre="corp-tbl", destino=tmp_p / "out_tema"
            )
            self.assertEqual(res.tema.logo_portada, "logo_portada.png")
            self.assertEqual(res.tema.pie_texto, "Documento Confidencial")
            self.assertEqual(res.tema.interlineado, 1.5)

    def test_normalizar_nombre_fuente_pdf(self):
        norm = extractor_tema._normalizar_nombre_fuente_pdf
        self.assertEqual(norm("ABCDEE+Arial-BoldMT"), "Arial")
        self.assertEqual(norm("TimesNewRomanPSMT"), "Times New Roman")
        self.assertEqual(norm("XCharter-Roman"), "Georgia")
        self.assertEqual(norm("Calibri-Bold"), "Calibri")
        self.assertEqual(norm("CMR10"), "Times New Roman")

    def test_extraer_tema_desde_pdf_portada_con_imagenes_y_roundtrip(self):
        import io

        import pymupdf
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            src_pdf = tmp_p / "plantilla_uni.docx.pdf"

            def _png_bytes(w: int, h: int, color: tuple[int, int, int]) -> bytes:
                buf = io.BytesIO()
                Image.new("RGB", (w, h), color).save(buf, format="PNG")
                return buf.getvalue()

            hdr_a = _png_bytes(100, 30, (30, 30, 30))
            hdr_b = _png_bytes(16, 60, (210, 15, 25))
            banner = _png_bytes(420, 60, (210, 15, 25))

            pdf = pymupdf.open()
            # Página 1: portada con encabezado compuesto (2 imágenes) y banner inferior
            p1 = pdf.new_page(width=595.0, height=842.0)  # A4
            p1.insert_image(pymupdf.Rect(440, 12, 520, 36), stream=hdr_a)
            p1.insert_image(pymupdf.Rect(524, 12, 536, 68), stream=hdr_b)
            p1.insert_image(pymupdf.Rect(60, 770, 420, 820), stream=banner)
            p1.insert_text((200, 350), "Proyecto Integrador Final", fontsize=22, fontname="hebo", color=(0.82, 0.06, 0.1))

            # Página 2: contenido con mismo encabezado compuesto, banner y tabla grid
            p2 = pdf.new_page(width=595.0, height=842.0)
            p2.insert_image(pymupdf.Rect(440, 12, 520, 36), stream=hdr_a)
            p2.insert_image(pymupdf.Rect(524, 12, 536, 68), stream=hdr_b)
            p2.insert_image(pymupdf.Rect(60, 770, 420, 820), stream=banner)
            p2.insert_text((72, 110), "1. Introduccion", fontsize=14, fontname="hebo", color=(0, 0, 0))
            for idx in range(5):
                p2.insert_text(
                    (72, 135 + idx * 14),
                    "Texto de cuerpo academico de prueba para medir margenes e interlineado real.",
                    fontsize=11,
                    fontname="helv",
                    color=(0, 0, 0),
                )
            # Dibujar tabla con rejilla completa (bordes horizontales y verticales)
            shape = p2.new_shape()
            for row in range(3):
                for col in range(2):
                    r = pymupdf.Rect(72 + col * 200, 240 + row * 24, 72 + (col + 1) * 200, 240 + (row + 1) * 24)
                    shape.draw_rect(r)
                    p2.insert_text((r.x0 + 6, r.y0 + 16), f"Celda {row},{col}", fontsize=10, fontname="helv")
            shape.finish(color=(0, 0, 0), width=0.8)
            shape.commit()

            pdf.save(str(src_pdf))
            pdf.close()

            res = extractor_tema.extraer_tema(src_pdf, destino=tmp_p / "tema_pdf")
            self.assertTrue(res.ruta_json.is_file())
            self.assertEqual(res.tema.nombre, "plantilla_uni")
            self.assertAlmostEqual(res.tema.ancho_pagina, 8.26, delta=0.03)
            self.assertAlmostEqual(res.tema.alto_pagina, 11.69, delta=0.03)
            self.assertEqual(res.tema.fuente, "Arial")
            self.assertEqual(res.tema.tamano_cuerpo, 11.0)
            self.assertEqual(res.tema.estilo_portada, "portada")
            self.assertEqual(res.tema.estilo_tabla, "grid")
            self.assertEqual(res.tema.imagen_encabezado, "header.png")
            self.assertIsNotNone(res.tema.banner_inferior)
            # Color primario rojo acento detectado
            r_col, g_col, b_col = res.tema.color_primario
            self.assertGreater(r_col, 170)
            self.assertLess(g_col, 60)

            # Roundtrip con MotorInstitucional: los activos recurrentes viven en header/footer (portada e interiores)
            doc_nuevo = inst.nuevo_documento_tematico(
                titulo="Informe Replicado desde PDF",
                tema=res.ruta_json,
                integrantes=["Ana Perez"],
            )
            sec_n = doc_nuevo.sections[0]
            self.assertIn("graphicData", sec_n.header._element.xml)
            self.assertIn("graphicData", sec_n.first_page_header._element.xml)
            self.assertIn("graphicData", sec_n.footer._element.xml)
            self.assertIn("graphicData", sec_n.first_page_footer._element.xml)

    def test_extraer_tema_desde_pdf_articulo_ignora_color_hipervinculo(self):
        import pymupdf

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            src_pdf = tmp_p / "paper_demo.pdf"
            pdf = pymupdf.open()
            for idx_p in range(3):
                p = pdf.new_page(width=595.0, height=842.0)
                if idx_p > 0:
                    p.insert_text((180, 35), "Running Header Scientific Preprint", fontsize=9, fontname="tiro")
                else:
                    p.insert_text((72, 95), "Titulo del Preprint Cientifico", fontsize=18, fontname="tibo")
                y = 130
                for _ in range(4):
                    p.insert_textbox(
                        pymupdf.Rect(72, y, 520, y + 60),
                        "Este es un parrafo extenso de contenido cientifico en la pagina para verificar "
                        "que el detector identifica correctamente el estilo articulo sin portada separada.",
                        fontsize=11,
                        fontname="tiro",
                    )
                    y += 70
                # Enlace azul puro en texto de cuerpo normal: no debe contaminar color_primario
                p.insert_text((72, 430), "https://example.org/recurso", fontsize=11, fontname="tiro", color=(0, 0, 1))
            pdf.save(str(src_pdf))
            pdf.close()

            res = extractor_tema.extraer_tema(src_pdf, nombre="paper-pdf", destino=tmp_p / "out_paper")
            self.assertEqual(res.tema.estilo_portada, "articulo")
            self.assertEqual(res.tema.fuente, "Times New Roman")
            self.assertEqual(res.tema.encabezado_texto, "Running Header Scientific Preprint")
            self.assertNotEqual(res.tema.color_primario, (0, 0, 255))

    def test_extraer_tema_formato_invalido_y_pdf_inexistente(self):
        with self.assertRaises(ValueError):
            extractor_tema.extraer_tema("plantilla.txt")
        with self.assertRaises(FileNotFoundError):
            extractor_tema.extraer_tema("/no/existe/plantilla.pdf")


class TestRegresionesTipograficasYTemas(unittest.TestCase):
    def test_negrita_al_inicio_no_se_trata_como_vinieta_y_multiplicacion_intacta(self):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = Document()
        p_neg = bloques.parrafo_estructurado(doc, "**Conclusión:** El resultado es 2 * 3 + 4 * 5 = 26.")
        self.assertEqual(p_neg.alignment, WD_ALIGN_PARAGRAPH.JUSTIFY)
        self.assertIsNone(p_neg.paragraph_format.first_line_indent)
        self.assertIn("2 * 3 + 4 * 5 = 26.", p_neg.text)
        self.assertTrue(p_neg.runs[0].bold)

        p_vin = bloques.parrafo_estructurado(doc, "* Elemento de lista real")
        self.assertEqual(p_vin.alignment, WD_ALIGN_PARAGRAPH.LEFT)
        self.assertIsNotNone(p_vin.paragraph_format.first_line_indent)

    def test_bloques_y_omml_heredan_fuente_del_tema_y_toc_se_rellena(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = inst.nuevo_documento_tematico(
                titulo="Informe Técnico",
                tema=_tema_custom_demo(),
                integrantes=["Ana Perez"],
                incluir_indice=True,
            )
            p_enun = bloques.enunciado_formal(doc, "Demostrar la propiedad.")
            omml.formula_bloque(doc, r"\forall x \in A", "Ecuación 1.")
            inst.titulo_seccion(doc, "1. Arquitectura Base", nivel=1, criterios="C1")
            inst.parrafo(doc, "Contenido técnico.")

            salida = Path(tmp) / "out_toc.docx"
            inst.guardar_documento(doc, salida)

            self.assertEqual(p_enun.runs[0].font.name, "Calibri")
            self.assertEqual(doc.paragraphs[-3].runs[0].font.name, "Calibri")
            self.assertIn("1. Arquitectura Base", doc.element.xml)
            self.assertNotIn("Actualiza el índice", doc.element.xml)

    def test_portada_prioriza_logo_portada_sobre_imagen_encabezado(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp) / "tema_dos_imgs"
            tdir.mkdir()
            # Crear dos imágenes con distinto tamaño/contenido para distinguirlas en el docx
            Image.new("RGB", (80, 80), (10, 20, 30)).save(tdir / "logo_grande.png")
            Image.new("RGB", (120, 25), (200, 10, 10)).save(tdir / "hdr_chico.png")
            (tdir / "theme.json").write_text(
                '{"nombre": "dos_imgs", "logo_portada": "logo_grande.png", "imagen_encabezado": "hdr_chico.png"}',
                encoding="utf-8",
            )
            doc = inst.nuevo_documento_tematico(
                titulo="Test Logo",
                tema=tdir / "theme.json",
                integrantes=["Ana Perez"],
            )
            # La imagen incrustada en el cuerpo (portada) debe ser logo_grande.png
            blobs_body = [
                rel.target_part.blob
                for rel in doc.part.rels.values()
                if "image" in str(rel.reltype)
            ]
            self.assertIn((tdir / "logo_grande.png").read_bytes(), blobs_body)

    def test_fuentes_comunes_carga_todas_en_bibliografia(self):
        from plantillas import apa_docx, fuentes_comunes

        bib = apa_docx.Bibliografia()
        claves = list(fuentes_comunes.FUENTES_CARRERA.keys())
        cargadas = fuentes_comunes.cargar_en_bibliografia(bib, *claves)
        self.assertEqual(cargadas, claves)
        self.assertEqual(bib.cita("russell_norvig"), "(Russell y Norvig, 2021)")
        self.assertEqual(bib.cita("copi_cohen"), "(Copi et al., 2018)")
        for clave in claves:
            entrada = bib.entrada(clave)
            self.assertTrue(len(entrada) > 15, f"Entrada vacía para {clave}")

        with self.assertRaises(KeyError):
            fuentes_comunes.cargar_en_bibliografia(bib, "clave_inexistente_xyz")

    def test_nuevo_documento_tematico_sincroniza_estilos_base_y_docente(self):
        from docx.shared import RGBColor

        doc = inst.nuevo_documento_tematico(
            titulo="Informe de Investigación",
            subtitulo="Metodología",
            tema=_tema_custom_demo(),
            docente="Dra. Laura Gómez",
            integrantes=["Ana Perez"],
        )
        self.assertEqual(doc.styles["Normal"].font.name, "Calibri")
        self.assertEqual(doc.styles["Heading 1"].font.name, "Calibri")
        self.assertEqual(doc.styles["Heading 1"].font.color.rgb, RGBColor(15, 76, 129))
        texto_portada = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("Docente: Dra. Laura Gómez", texto_portada)

        p = bloques.parrafo_estructurado(doc, "Párrafo heredado.")
        self.assertEqual(p.runs[0].font.name, "Calibri")
        tbl = bloques.tabla_academica(doc, ["A", "B"], [["1", "2"]])
        self.assertEqual(tbl.rows[0].cells[0].paragraphs[0].runs[0].font.name, "Calibri")

    def test_apa_nuevo_documento_hereda_formato_de_materia_md(self):
        from plantillas import apa_docx

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            env_tmp = tmp_p / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ana Perez"\nINSTITUCION="Universidad Ejemplo"\n'
                'CARRERA="Software"\nSUFIJO_ARCHIVOS="Perez_Ana"\n',
                encoding="utf-8",
            )
            mat_dir = tmp_p / "materias" / "arq"
            tar_dir = mat_dir / "A1_Prueba"
            tar_dir.mkdir(parents=True)
            tjson = tmp_p / "tema_mat.json"
            tjson.write_text('{"nombre": "tema_mat", "fuente": "Calibri"}', encoding="utf-8")
            (mat_dir / "MATERIA.md").write_text(
                "# Arquitectura\n\n| Campo | Valor |\n|---|---|\n"
                "| Docente | Dr. Carlos Ruiz |\n"
                f"| Formato que pide el docente | {tjson.as_posix()} |\n",
                encoding="utf-8",
            )
            (tar_dir / "TAREA.md").write_text(
                "# A1 — Prueba\n\n- **Estado:** pendiente\n\n## Formato\n<!-- vacio -->\n",
                encoding="utf-8",
            )
            with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(apa_docx, "_config", None):
                doc, _fig, _tab = apa_docx.nuevo_documento(
                    titulo="Diseño Base",
                    materia="Arquitectura",
                    salida=tar_dir / "out.docx",
                    tarea=tar_dir,
                )
            self.assertEqual(doc.styles["Normal"].font.name, "Calibri")
            self.assertIn("Docente: Dr. Carlos Ruiz", "\n".join(p.text for p in doc.paragraphs))

    def test_comprobar_inspecciona_tablas_sin_falso_positivo_en_codigo(self):
        from plantillas import visual

        with tempfile.TemporaryDirectory() as tmp:
            doc = inst.nuevo_documento_tematico(
                titulo="Auditoría Tablas",
                tema=_tema_custom_demo(),
                integrantes=["Ana Perez"],
            )
            inst.titulo_seccion(doc, "1. Resultados", nivel=1, criterios="C1")
            inst.tabla(
                doc,
                encabezados=["Concepto", "Detalle"],
                filas=[["Criterio", "Validado según (Russell y Norvig, 2021)"]],
            )
            visual.bloque_codigo_word(
                doc,
                "def fn(**kwargs):\n    return 2 ** 3\n",
                archivo="demo.py",
                lenguaje="Python",
            )
            ruta = Path(tmp) / "tablas.docx"
            inst.guardar_documento(doc, ruta)

            analisis = comprobar.analizar(ruta)
            self.assertTrue(any(ap == "Russell" and an == "2021" for ap, an, _ in analisis.citas))
            self.assertFalse(
                any("Markdown" in w for w in analisis.avisos_tipograficos),
                f"Falso positivo de Markdown en bloque de código: {analisis.avisos_tipograficos}",
            )

    def test_comprobar_detecta_citas_autores_institucionales_multipalabra(self):
        citas = list(
            comprobar._citas(
                "Conforme a (International Organization for Standardization, 2023) y "
                "(Parlamento Europeo y Consejo de la Unión Europea, 2016) y (Russell y Norvig, 2021)."
            )
        )
        self.assertEqual(len(citas), 3)
        self.assertTrue(
            comprobar._coincide(
                citas[0][0],
                citas[0][1],
                "International Organization for Standardization. (2023). Systems and software engineering.",
            )
        )
        self.assertTrue(
            comprobar._coincide(
                citas[1][0],
                citas[1][1],
                "Parlamento Europeo y Consejo de la Unión Europea. (2016). Reglamento (UE) 2016/679.",
            )
        )
        self.assertTrue(
            comprobar._coincide(
                citas[2][0],
                citas[2][1],
                "Russell, S., y Norvig, P. (2021). Artificial Intelligence.",
            )
        )

    def test_ficha_lee_formato_inline_cuando_no_hay_seccion(self):
        from plantillas import ficha

        t = ficha.leer_tarea(RAIZ / "examples" / "ejemplo_completo")
        self.assertEqual(t.formato, "apa7")

    def test_formato_institucional_limpia_markdown_y_emite_campo_page_completo(self):
        doc = inst.nuevo_documento_tematico(
            titulo="Prueba Limpieza",
            tema=_tema_custom_demo(),
            integrantes=["Ana Perez"],
        )
        p = inst.titulo_seccion(doc, "1. **Sección** con *énfasis*", nivel=1, criterios="C1")
        self.assertEqual(p.text, "1. Sección con énfasis")
        footer_xml = doc.sections[0].footer._element.xml
        self.assertIn('fldCharType="begin"', footer_xml)
        self.assertIn('fldCharType="separate"', footer_xml)
        self.assertIn('fldCharType="end"', footer_xml)
        self.assertIn('dirty="true"', footer_xml)
        # Re-exportaciones autosuficientes en formato_institucional
        self.assertTrue(callable(inst.Bibliografia))
        self.assertTrue(callable(inst.referencias))
        self.assertTrue(callable(inst.vinieta))
        self.assertTrue(callable(inst.salto_de_pagina))

    def test_resumen_ejecutivo_hereda_tema_y_celda_tabla_soporta_codigo_inline(self):
        from plantillas import visual

        tema_compacto = temas.TemaDocumental(
            nombre="compacto",
            fuente="Times New Roman",
            interlineado=1.08,
            estilo_tabla="apa",
        )
        doc = inst.nuevo_documento_tematico(
            titulo="Coherencia Temática",
            tema=tema_compacto,
            integrantes=["Ana Perez"],
        )
        p_res = bloques.resumen_ejecutivo(doc, "Síntesis experimental.", palabras_clave=["APA"])
        self.assertAlmostEqual(p_res.paragraph_format.line_spacing, 1.08, places=2)

        t = inst.tabla(
            doc,
            encabezados=["Expresión", "Comando"],
            filas=[["2 * 3 * 4 = 24", "Ejecutar `tareas verificar` con x^2"]],
        )
        celda_expr = t.rows[1].cells[0].paragraphs[0]
        self.assertEqual(celda_expr.text, "2 * 3 * 4 = 24")
        self.assertFalse(any(r.italic for r in celda_expr.runs))

        celda_cmd = t.rows[1].cells[1].paragraphs[0]
        self.assertNotIn("`", celda_cmd.text)
        self.assertTrue(any(r.font.name == "Courier New" for r in celda_cmd.runs))
        self.assertTrue(any(r.font.superscript for r in celda_cmd.runs))
        self.assertIsNotNone(visual.EstilosTabla.APA)

    def test_cli_tarea_acepta_formato_en_linea_de_comandos(self):
        from types import SimpleNamespace

        from plantillas import ficha, tareas

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env_tmp = tmp_path / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ana Perez"\n'
                'INSTITUCION="Universidad Ejemplo"\n'
                'CARRERA="Software"\n'
                'SUFIJO_ARCHIVOS="Perez_Ana"\n',
                encoding="utf-8",
            )
            materias_tmp = tmp_path / "materias"
            (materias_tmp / "redes").mkdir(parents=True)
            (materias_tmp / "redes" / "MATERIA.md").write_text("# Redes\n", encoding="utf-8")

            args = SimpleNamespace(
                materia="redes",
                codigo="P1",
                titulo="Arquitectura Zero Trust",
                enunciado=None,
                tipo=None,
                modalidad="individual",
                grupal=False,
                grupo=None,
                integrantes=None,
                estudiante=None,
                formato="apa7",
            )
            with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(
                tareas, "MATERIAS", materias_tmp
            ):
                tareas.cmd_tarea(args)

            t = ficha.leer_tarea(materias_tmp / "redes" / "P1_Arquitectura_Zero_Trust")
            self.assertEqual(t.formato, "apa7")

    def test_rfonts_en_portada_tablas_toc_y_etiqueta_omml(self):
        from docx.oxml.ns import qn

        from plantillas import omml

        doc = inst.nuevo_documento_tematico(
            titulo="Verificación Tipográfica",
            subtitulo="Auditoría OpenXML",
            tema=_tema_custom_demo(),
            integrantes=["Ana Perez"],
            incluir_indice=True,
        )
        t = inst.tabla(doc, encabezados=["Clave", "Valor"], filas=[["A", "**B** con `codigo`"]])
        omml.formula_bloque(doc, r"x + y = z", "Ecuación 1.")

        # Portada y TOC deben fijar rFonts en los 4 alfabetos
        runs_titulo = [r for p in doc.paragraphs if p.text == "Verificación Tipográfica" for r in p.runs]
        self.assertTrue(runs_titulo)
        rfonts_tit = runs_titulo[0]._element.find(f".//{qn('w:rFonts')}")
        self.assertIsNotNone(rfonts_tit)
        self.assertEqual(rfonts_tit.get(qn("w:ascii")), "Calibri")

        # Título del TOC debe heredar el color primario del tema técnico (#0F4C81)
        runs_toc = [r for p in doc.paragraphs if p.text == "Tabla de Contenidos" for r in p.runs]
        self.assertTrue(runs_toc)
        self.assertEqual(str(runs_toc[0].font.color.rgb), "0F4C81")

        # Celda de tabla con markdown unificado debe fijar rFonts
        r_celda = t.rows[1].cells[1].paragraphs[0].runs[0]
        rfonts_celda = r_celda._element.find(f".//{qn('w:rFonts')}")
        self.assertIsNotNone(rfonts_celda)
        self.assertEqual(rfonts_celda.get(qn("w:ascii")), "Calibri")

    def test_ejemplo_completo_pasa_comprobar_sin_errores_ni_avisos(self):
        import importlib.util

        from plantillas import comprobar

        ejemplo_dir = config.RAIZ / "examples" / "ejemplo_completo"
        spec = importlib.util.spec_from_file_location(
            "ejemplo_completo_mod", ejemplo_dir / "generar_documento.py"
        )
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "DEMO1_Ejemplo_Informe_Rubric_Driven.docx"
            mod.construir_documento(salida)
            inf = comprobar.comprobar(ejemplo_dir, docx=salida)
            self.assertTrue(inf.ok, f"Errores inesperados: {inf.errores}")
            avisos_relevantes = [
                a for a in inf.avisos if "más reciente que el .docx" not in a
            ]
            self.assertEqual(avisos_relevantes, [], f"Avisos inesperados: {avisos_relevantes}")

    def test_tema_json_sin_nombre_usa_carpeta_y_hereda_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp) / "mi-revista"
            carpeta.mkdir()
            ruta = carpeta / "theme.json"
            ruta.write_text('{"hereda": "arxiv", "tamano_cuerpo": 10.5}\n', encoding="utf-8")

            tema = temas.cargar_tema(ruta)
            self.assertEqual(tema.nombre, "mi-revista")
            self.assertEqual(tema.fuente, "Georgia")
            self.assertEqual(tema.estilo_portada, "articulo")
            self.assertEqual(tema.tamano_cuerpo, 10.5)

            ruta_bad = carpeta / "bad.json"
            ruta_bad.write_text('{"color_primario": [300, 0, 0]}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                temas.cargar_tema(ruta_bad)

    def test_apa_docx_getattr_dinamico_lee_env(self):
        from plantillas import apa_docx

        with tempfile.TemporaryDirectory() as tmp:
            env_tmp = Path(tmp) / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ada Lovelace"\n'
                'INSTITUCION="Instituto Demo"\n'
                'CARRERA="Computacion"\n'
                'SUFIJO_ARCHIVOS="Lovelace_Ada"\n',
                encoding="utf-8",
            )
            with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(
                apa_docx, "_config", None
            ):
                self.assertEqual(apa_docx.NOMBRE_ESTUDIANTE, "Ada Lovelace")
                self.assertEqual(apa_docx.SUFIJO_ARCHIVOS, "Lovelace_Ada")

    def test_cmd_materia_rechaza_path_traversal(self):
        import types

        from plantillas import tareas

        with tempfile.TemporaryDirectory() as tmp:
            env_tmp = Path(tmp) / ".env"
            env_tmp.write_text(
                'NOMBRE_ESTUDIANTE="Ana Perez"\n'
                'INSTITUCION="Universidad"\n'
                'CARRERA="Software"\n'
                'SUFIJO_ARCHIVOS="Perez_Ana"\n',
                encoding="utf-8",
            )
            materias_tmp = Path(tmp) / "materias"
            materias_tmp.mkdir()
            for malo in ("..", ".", "../etc", "a/b", "con espacios"):
                args = types.SimpleNamespace(carpeta=malo, nombre="Materia")
                with mock.patch.object(config, "ARCHIVO_ENV", env_tmp), mock.patch.object(
                    tareas, "MATERIAS", materias_tmp
                ):
                    with self.assertRaises(SystemExit):
                        tareas.cmd_materia(args)

    def test_openxml_utils_idempotente_y_bibliografia_desacoplada(self):
        from docx import Document
        from docx.oxml.ns import qn

        import plantillas
        from plantillas import apa_docx, bibliografia, openxml_utils

        self.assertTrue(bool(plantillas.__version__))
        self.assertIs(apa_docx.Bibliografia, bibliografia.Bibliografia)
        self.assertIs(inst.Bibliografia, bibliografia.Bibliografia)

        doc = Document()
        t = doc.add_table(rows=1, cols=1)
        celda = t.rows[0].cells[0]
        openxml_utils.set_borde_celda(celda, color="111111")
        openxml_utils.set_borde_celda(celda, color="222222")
        openxml_utils.sombrear_celda(celda, "EEEEEE")
        openxml_utils.sombrear_celda(celda, "DDDDDD")
        tc_pr = celda._tc.get_or_add_tcPr()
        self.assertEqual(len(tc_pr.findall(qn("w:tcBorders"))), 1)
        self.assertEqual(len(tc_pr.findall(qn("w:shd"))), 1)

    def test_extractor_tema_conserva_pagina_a4_y_estilo_articulo(self):
        from docx import Document
        from docx.shared import Inches

        from plantillas import extractor_tema

        with tempfile.TemporaryDirectory() as tmp:
            origen = Path(tmp) / "preprint_a4.docx"
            doc = Document()
            sec = doc.sections[0]
            sec.page_width = Inches(8.27)
            sec.page_height = Inches(11.69)
            doc.add_heading("1. Introducción", level=1)
            doc.add_paragraph("Texto académico en formato artículo A4.")
            doc.save(origen)

            res = extractor_tema.extraer_tema_desde_docx(origen, destino=Path(tmp) / "tema_a4")
            self.assertAlmostEqual(res.tema.ancho_pagina, 8.27, places=2)
            self.assertAlmostEqual(res.tema.alto_pagina, 11.69, places=2)
            self.assertEqual(res.tema.estilo_portada, "articulo")

    def test_tablas_docx_desacoplado_y_autoria_unificada(self):
        from docx import Document

        from plantillas import ficha, tablas_docx, visual

        self.assertIs(visual.tabla_estilizada, tablas_docx.tabla_estilizada)
        self.assertIs(visual.bloque_codigo_word, tablas_docx.bloque_codigo_word)

        doc = Document()
        t = tablas_docx.tabla_estilizada(doc, ["Col1", "Col2"], [["a", "b"]], estilo="apa")
        self.assertEqual(len(t.rows), 2)

        es_grupal, grupo, integ = ficha.normalizar_autoria(
            modalidad="grupal", grupo="Grupo 2", integrantes="Ana, Luis"
        )
        self.assertTrue(es_grupal)
        self.assertEqual(grupo, "Grupo 2")
        self.assertEqual(integ, ["Ana", "Luis"])

        es_grupal2, grupo2, integ2 = ficha.normalizar_autoria(
            modalidad="individual", grupo="N/A", cfg={"NOMBRE_ESTUDIANTE": "Ana Perez"}
        )
        self.assertFalse(es_grupal2)
        self.assertIsNone(grupo2)
        self.assertEqual(integ2, ["Ana Perez"])

    def test_config_resolver_raiz_con_env_y_omml_deprecation(self):
        import os
        import warnings

        from docx import Document

        from plantillas import omml

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"DOCUMENT_GENERATOR_HOME": tmp}):
                self.assertEqual(config.resolver_raiz(), Path(tmp).resolve())

        doc = Document()  # noqa: F841 - usado por frame implícito en la prueba de deprecación
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            omml.formula_bloque("x + 1 = 2")
            self.assertTrue(any(issubclass(item.category, DeprecationWarning) for item in w))

    def test_resumen_apa7_sin_sangria_y_palabras_clave_en_cursiva(self):
        from plantillas import apa_docx

        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "apa7_con_resumen.docx"
            doc, _, _ = apa_docx.nuevo_documento(
                titulo="Estudio APA 7",
                materia="Metodología",
                salida=salida,
                nombre="Ana Pérez",
                institucion="Universidad Ejemplo",
                carrera="Ingeniería",
                formato="apa7",
                resumen="Este resumen valida el formato oficial APA 7 sin sangría de primera línea.",
                palabras_clave=["APA 7", "OpenXML", "rigor académico"],
            )
            textos = [p.text for p in doc.paragraphs]
            self.assertIn("Resumen", textos)
            idx_res = textos.index("Resumen")
            p_res = doc.paragraphs[idx_res + 1]
            self.assertIn("sin sangría", p_res.text)
            self.assertIsNone(p_res.paragraph_format.first_line_indent)

            p_kw = doc.paragraphs[idx_res + 2]
            self.assertTrue(p_kw.text.startswith("Palabras clave: "))
            self.assertTrue(p_kw.runs[0].italic)
            self.assertFalse(p_kw.runs[0].bold)
            self.assertAlmostEqual(p_kw.paragraph_format.first_line_indent.inches, 0.5, places=2)

    def test_preset_paper_estilo_google_enlaces_contacto_y_pie_centrado(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = inst.nuevo_documento_tematico(
            titulo="Dream-Style Preprint",
            subtitulo="CS.AI",
            tema="paper",
            institucion="Laboratorio de IA",
            integrantes=["Ana Pérez", "Luis Gómez"],
            resumen="Resumen conciso en texto regular estilo preprint.",
            palabras_clave=["IA", "Preprint"],
            enlaces=["GitHub: github.com/ejemplo/repo", "Web: ejemplo.org"],
            contacto="ana@ejemplo.org",
        )
        textos = [p.text for p in doc.paragraphs]
        self.assertTrue(any("github.com/ejemplo/repo" in t for t in textos))
        sec = doc.sections[0]
        self.assertEqual(sec.footer.paragraphs[0].alignment, WD_ALIGN_PARAGRAPH.CENTER)
        fp_textos = [p.text for p in sec.first_page_footer.paragraphs]
        self.assertTrue(any("ana@ejemplo.org" in t for t in fp_textos))

    def test_encabezado_acento_derecho_dinamico_e_imagen_pie_recurrente(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp) / "tema_inst_dinamico"
            tdir.mkdir()
            Image.new("RGB", (480, 64), (233, 0, 41)).save(tdir / "footer.png")
            (tdir / "theme.json").write_text(
                '{\n'
                '  "nombre": "inst_dinamico",\n'
                '  "fuente": "Arial",\n'
                '  "tamano_cuerpo": 12.0,\n'
                '  "ancho_pagina": 8.27,\n'
                '  "alto_pagina": 11.69,\n'
                '  "color_primario": "#E90029",\n'
                '  "estilo_encabezado": "acento_derecho",\n'
                '  "encabezado_subtitulo": "Actividades de aprendizaje",\n'
                '  "imagen_pie": "footer.png",\n'
                '  "mostrar_encabezado_en_portada": true,\n'
                '  "mostrar_pie_en_portada": true\n'
                '}\n',
                encoding="utf-8",
            )
            doc = inst.nuevo_documento_tematico(
                titulo="Taller Práctico 2",
                subtitulo="Representación del Conocimiento",
                tema=tdir / "theme.json",
                integrantes=["Ana Pérez", "Luis Gómez"],
                modalidad="grupal",
                grupo="Grupo 2",
                unidad="Unidad 3",
                tipo_actividad="Taller Práctico",
            )
            sec = doc.sections[0]
            hdr_xml = sec.header._element.xml
            fp_hdr_xml = sec.first_page_header._element.xml
            ftr_xml = sec.footer._element.xml
            fp_ftr_xml = sec.first_page_footer._element.xml

            # Encabezado vectorial dinámico en portada e interiores con barra roja #E90029
            self.assertIn("Unidad 3", hdr_xml)
            self.assertIn("Taller Práctico", hdr_xml)
            self.assertIn('w:fill="E90029"', hdr_xml)
            self.assertIn("Unidad 3", fp_hdr_xml)
            self.assertIn("Taller Práctico", fp_hdr_xml)

            # Sin <w:tblW w:type="auto"/> duplicado y con <w:tblGrid> exacto para LibreOffice
            self.assertNotIn('w:type="auto"', hdr_xml)
            self.assertNotIn('w:type="auto"', ftr_xml)
            self.assertEqual(hdr_xml.count("<w:tblW "), 1)
            self.assertEqual(ftr_xml.count("<w:tblW "), 1)
            self.assertEqual(hdr_xml.count("<w:gridCol "), 2)
            self.assertEqual(ftr_xml.count("<w:gridCol "), 2)

            # Pie gráfico recurrente en portada (sin PAGE) e interiores (con PAGE)
            self.assertIn("graphicData", ftr_xml)
            self.assertIn("PAGE", ftr_xml)
            self.assertIn("graphicData", fp_ftr_xml)
            self.assertNotIn("PAGE", fp_ftr_xml)

            # Márgenes seguros aplicados
            self.assertGreaterEqual(sec.top_margin.inches, 1.12)
            self.assertGreaterEqual(sec.bottom_margin.inches, 1.05)

    def test_extractor_docx_extrae_imagen_de_pie_de_pagina(self):
        from docx import Document
        from docx.shared import Inches
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            img_ftr = tmp_p / "pie_marca.png"
            Image.new("RGB", (360, 50), (220, 10, 35)).save(img_ftr)

            src_docx = tmp_p / "con_pie_grafico.docx"
            doc = Document()
            doc.sections[0].footer.paragraphs[0].add_run().add_picture(str(img_ftr), width=Inches(4.0))
            doc.add_paragraph("Cuerpo principal del documento institucional.")
            doc.save(str(src_docx))

            res = extractor_tema.extraer_tema_desde_docx(src_docx, nombre="pie-docx", destino=tmp_p / "out")
            self.assertEqual(res.tema.imagen_pie, "footer.png")
            self.assertTrue(res.tema.mostrar_pie_en_portada)
            self.assertTrue((tmp_p / "out" / "footer.png").is_file())

    def test_extractor_pdf_normaliza_a4_sin_falso_positivo_sangria_y_prioriza_color_marca(self):
        import io

        import pymupdf
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            src_pdf = tmp_p / "institucional.pdf"

            def _png(w: int, h: int, color: tuple[int, int, int]) -> bytes:
                buf = io.BytesIO()
                Image.new("RGB", (w, h), color).save(buf, format="PNG")
                return buf.getvalue()

            hdr_bar = _png(14, 70, (255, 0, 0))
            hdr_txt = _png(100, 30, (20, 20, 20))
            ftr_brand = _png(450, 60, (232, 0, 40))

            pdf = pymupdf.open()
            for idx in range(2):
                p = pdf.new_page(width=596.0, height=842.0)  # A4 con redondeo +1pt
                p.insert_image(pymupdf.Rect(440, 10, 520, 35), stream=hdr_txt)
                p.insert_image(pymupdf.Rect(524, 10, 536, 70), stream=hdr_bar)
                p.insert_image(pymupdf.Rect(58, 778, 426, 826), stream=ftr_brand)
                if idx == 1:
                    # Párrafo normal sin sangría + lista numerada (no debe disparar sangria_primera_linea)
                    p.insert_textbox(
                        pymupdf.Rect(57, 90, 540, 200),
                        "Este parrafo de cuerpo normal comienza alineado al margen izquierdo sin sangria "
                        "en la primera linea y ocupa varias lineas consecutivas dentro de la caja de texto.",
                        fontsize=12,
                        fontname="helv",
                    )
                    p.insert_text((75, 220), "1. Elemento de lista numerada.", fontsize=12, fontname="helv")
            pdf.save(str(src_pdf))
            pdf.close()

            res = extractor_tema.extraer_tema(src_pdf, nombre="inst-a4", destino=tmp_p / "out")
            self.assertAlmostEqual(res.tema.ancho_pagina, 8.27, places=2)
            self.assertAlmostEqual(res.tema.alto_pagina, 11.69, places=2)
            self.assertFalse(res.tema.sangria_primera_linea)
            self.assertEqual(res.tema.imagen_pie, "footer.png")
            self.assertTrue(res.tema.mostrar_pie_en_portada)
            self.assertTrue(res.tema.mostrar_encabezado_en_portada)
            # Debe priorizar el rojo de marca del footer (232, 0, 40) sobre el rojo puro (255, 0, 0) del header
            r_c, g_c, b_c = res.tema.color_primario
            self.assertGreater(b_c, 20)
            self.assertGreater(r_c, 200)

    def test_tema_institucional_con_norma_apa7_estricta(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Pt, RGBColor

        from plantillas import apa_docx

        tema_apa_inst = temas.TemaDocumental(
            nombre="inst_apa7_test",
            fuente="Times New Roman",
            tamano_cuerpo=12.0,
            tamano_h1=12.0,
            tamano_h2=12.0,
            tamano_h3=12.0,
            interlineado=2.0,
            espacio_despues=0.0,
            sangria_primera_linea=True,
            sangria_pulgadas=0.5,
            alineacion_cuerpo="left",
            h1_centrado=True,
            h1_color_primario=False,
            norma_apa7=True,
            color_primario=(233, 0, 41),
            color_texto=(0, 0, 0),
            estilo_tabla="apa",
            estilo_encabezado="acento_derecho",
            mostrar_encabezado_en_portada=True,
        )
        doc = inst.nuevo_documento_tematico(
            titulo="Tarea APA 7 Institucional",
            subtitulo="Representación del Conocimiento",
            tema=tema_apa_inst,
            integrantes=["Ana Pérez"],
            unidad="Unidad 1",
            tipo_actividad="Actividades de aprendizaje",
        )
        p_h1 = inst.titulo_seccion(doc, "Marco Teórico", nivel=1, criterios="C1")
        p_h4 = inst.titulo_seccion(doc, "Subsección nivel cuatro", nivel=4)
        p_h5 = inst.titulo_seccion(doc, "Subsección nivel cinco", nivel=5)
        p_txt = apa_docx.parrafo(doc, "Párrafo académico con sangría APA 7 y alineación izquierda.")

        # H1 centrado en negro (no rojo primario), sin espacio extra bajo doble espacio
        self.assertEqual(p_h1.alignment, WD_ALIGN_PARAGRAPH.CENTER)
        self.assertEqual(p_h1.runs[0].font.color.rgb, RGBColor(0, 0, 0))
        self.assertEqual(p_h1.paragraph_format.space_before, Pt(0))
        self.assertEqual(p_h1.paragraph_format.space_after, Pt(0))

        # Niveles 4 y 5 con sangría 0.5" y punto final
        self.assertTrue(p_h4.text.endswith("."))
        self.assertAlmostEqual(p_h4.paragraph_format.first_line_indent.inches, 0.5, places=2)
        self.assertTrue(p_h5.text.endswith("."))
        self.assertTrue(bool(p_h5.runs[0].italic))
        self.assertAlmostEqual(p_h5.paragraph_format.first_line_indent.inches, 0.5, places=2)

        # Párrafo con sangría 0.5", alineación izquierda y doble espacio
        self.assertEqual(p_txt.alignment, WD_ALIGN_PARAGRAPH.LEFT)
        self.assertAlmostEqual(p_txt.paragraph_format.first_line_indent.inches, 0.5, places=2)
        self.assertEqual(p_txt.paragraph_format.line_spacing, 2.0)

        # Identidad institucional preservada en encabezado (barra carmesí #E90029)
        self.assertIn('w:fill="E90029"', doc.sections[0].header._element.xml)

    def test_extractor_pdf_universal_vectores_sin_imagenes_portada_centrada_y_linea_inferior(self):
        import pymupdf

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            src_pdf = tmp_p / "informe_corporativo_vectorial.pdf"
            pdf = pymupdf.open()

            # Arquetipo 1: Informe corporativo verde con portada centrada, línea inferior en header
            # y banda vectorial en el pie (cero imágenes raster en todo el PDF)
            for idx in range(2):
                p = pdf.new_page(width=612.0, height=792.0)  # US Letter
                shape = p.new_shape()
                # Filete horizontal verde en encabezado
                shape.draw_rect(pymupdf.Rect(72, 48, 540, 50))
                shape.finish(fill=(0.06, 0.45, 0.28), color=(0.06, 0.45, 0.28))
                # Banda vectorial inferior corporativa
                shape.draw_rect(pymupdf.Rect(72, 740, 540, 764))
                shape.finish(fill=(0.06, 0.45, 0.28), color=(0.06, 0.45, 0.28))
                shape.commit()

                if idx == 0:
                    p.insert_text((210, 320), "INFORME ANUAL 2026", fontsize=20, fontname="hebo", color=(0.06, 0.45, 0.28))
                    p.insert_text((230, 360), "Dirección Técnica", fontsize=12, fontname="helv", color=(0.4, 0.4, 0.4))
                else:
                    p.insert_text((72, 34), "Informe Técnico Corporativo", fontsize=9, fontname="helv", color=(0.4, 0.4, 0.4))
                    p.insert_textbox(
                        pymupdf.Rect(72, 100, 540, 260),
                        "Texto de cuerpo corporativo sin imágenes raster para validar la extracción "
                        "universal de encabezados con línea inferior, banda vectorial de pie de página "
                        "y detección automática de portada centrada.",
                        fontsize=11,
                        fontname="helv",
                        color=(0.1, 0.1, 0.1),
                    )
            pdf.save(str(src_pdf))
            pdf.close()

            res = extractor_tema.extraer_tema(src_pdf, nombre="corp-verde", destino=tmp_p / "out_corp")
            self.assertEqual(res.tema.estilo_encabezado, "linea_inferior")
            self.assertEqual(res.tema.alineacion_portada, "center")
            self.assertEqual(res.tema.imagen_pie, "footer.png")
            self.assertTrue((tmp_p / "out_corp" / "footer.png").is_file())
            self.assertTrue(res.tema.mostrar_pie_en_portada)
            r_c, g_c, b_c = res.tema.color_primario
            self.assertGreater(g_c, r_c)
            self.assertGreater(g_c, 90)

            # Roundtrip con portada centrada y encabezado linea_inferior
            doc_rep = inst.nuevo_documento_tematico(
                titulo="Reporte Replicado",
                subtitulo="Área Técnica",
                tema=res.ruta_json,
                integrantes=["Ana Pérez"],
            )
            self.assertIn("pBdr", doc_rep.sections[0].header._element.xml)
            self.assertIn("graphicData", doc_rep.sections[0].footer._element.xml)

    def test_extractor_docx_universal_portada_izquierda_y_color_de_tabla(self):
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        with tempfile.TemporaryDirectory() as tmp:
            tmp_p = Path(tmp)
            src_docx = tmp_p / "rfc_izquierda.docx"
            doc = Document()

            p_tit = doc.add_paragraph("RFC-042: Arquitectura Distribuida")
            p_tit.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p_sub = doc.add_paragraph("Ingeniería de Plataforma")
            p_sub.alignment = WD_ALIGN_PARAGRAPH.LEFT
            doc.add_page_break()

            p_body = doc.add_paragraph(
                "Este párrafo de especificación técnica supera los sesenta caracteres y usa alineación "
                "a la izquierda para comprobar la inferencia automática de alineacion_cuerpo en DOCX."
            )
            p_body.alignment = WD_ALIGN_PARAGRAPH.LEFT

            tbl = doc.add_table(rows=2, cols=2)
            for celda in tbl.rows[0].cells:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:fill"), "2B579A")
                celda._tc.get_or_add_tcPr().append(shd)
                celda.text = "Col"
            doc.save(str(src_docx))

            res = extractor_tema.extraer_tema_desde_docx(src_docx, nombre="rfc-izq", destino=tmp_p / "out_rfc")
            self.assertEqual(res.tema.alineacion_portada, "left")
            self.assertEqual(res.tema.alineacion_cuerpo, "left")
            self.assertEqual(res.tema.color_primario, (43, 87, 154))


if __name__ == "__main__":
    unittest.main()
