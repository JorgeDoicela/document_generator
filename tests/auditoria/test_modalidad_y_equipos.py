# -*- coding: utf-8 -*-
"""Pruebas unitarias e integración para trabajos individuales y grupales en todos los motores."""
from __future__ import annotations

import argparse
import os
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

from docx import Document

from plantillas import tareas as tareas_cli
from plantillas.auditoria import ficha
from plantillas.backends import backend_latex, backend_typst
from plantillas.cli import comandos_documentales, comandos_gestion
from plantillas.estilos import temas
from plantillas.nucleo import config, ir_documento
from plantillas.wordml import apa_docx, formato_institucional, markdown_docx

ENV_BASE = (
    'NOMBRE_ESTUDIANTE="Ana Perez"\n'
    'INSTITUCION="Universidad Tecnica"\n'
    'CARRERA="Ingenieria de Software"\n'
    'SUFIJO_ARCHIVOS="Perez_Ana"\n'
    'GRUPO_DEFECTO="Grupo 1"\n'
    'INTEGRANTES_DEFECTO="Ana Perez, Luis Gomez, Sofia Martinez"\n'
    'COPIAR_PDF_DESCARGAS="false"\n'
)

MD_SIN_AUTORIA = """---
titulo: "Diseño de Arquitectura Resiliente"
resumen: "Resumen técnico de prueba."
---

# 1. Introducción {#C1}

Contenido suficientemente claro para validar la generación multi-motor.
"""


class _BaseConEnvAislado(unittest.TestCase):
    """Aísla RUBRIC_DRIVEN_ENV y la caché de apa_docx para no depender del .env real."""

    def setUp(self) -> None:
        self._tmp_env = tempfile.TemporaryDirectory()
        self.env_path = Path(self._tmp_env.name) / ".env"
        self.env_path.write_text(ENV_BASE, encoding="utf-8")
        self._env_anterior = os.environ.get("RUBRIC_DRIVEN_ENV")
        os.environ["RUBRIC_DRIVEN_ENV"] = str(self.env_path)
        apa_docx._config = None

    def tearDown(self) -> None:
        if self._env_anterior is None:
            os.environ.pop("RUBRIC_DRIVEN_ENV", None)
        else:
            os.environ["RUBRIC_DRIVEN_ENV"] = self._env_anterior
        apa_docx._config = None
        self._tmp_env.cleanup()


class TestNormalizacionAutoria(_BaseConEnvAislado):
    def test_individual_usa_estudiante_env(self) -> None:
        cfg = config.cargar()
        es_grupal, grupo, autores = ficha.normalizar_autoria(modalidad="individual", cfg=cfg)
        self.assertFalse(es_grupal)
        self.assertIsNone(grupo)
        self.assertEqual(autores, ["Ana Perez"])

    def test_grupal_hereda_grupo_e_integrantes_defecto_de_env(self) -> None:
        cfg = config.cargar()
        es_grupal, grupo, autores = ficha.normalizar_autoria(modalidad="grupal", cfg=cfg)
        self.assertTrue(es_grupal)
        self.assertEqual(grupo, "Grupo 1")
        self.assertEqual(autores, ["Ana Perez", "Luis Gomez", "Sofia Martinez"])

    def test_grupal_inferido_por_multiples_integrantes(self) -> None:
        es_grupal, grupo, autores = ficha.normalizar_autoria(
            integrantes=["Carlos Ruiz", "Elena Vidal"],
            cfg={},
        )
        self.assertTrue(es_grupal)
        self.assertIsNone(grupo)
        self.assertEqual(autores, ["Carlos Ruiz", "Elena Vidal"])

    def test_grupo_excluido_explicitamente_no_usa_grupo_defecto(self) -> None:
        cfg = config.cargar()
        es_grupal, grupo, autores = ficha.normalizar_autoria(
            modalidad="grupal",
            grupo="n/a",
            integrantes=["Ana Perez", "Luis Gomez"],
            cfg=cfg,
        )
        self.assertTrue(es_grupal)
        self.assertIsNone(grupo)
        self.assertEqual(autores, ["Ana Perez", "Luis Gomez"])

    def test_leer_tarea_opcional_no_silencia_error_de_lectura(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            # Sin TAREA.md: None sin advertencia
            with warnings.catch_warnings(record=True) as capturadas:
                warnings.simplefilter("always")
                self.assertIsNone(ficha.leer_tarea_opcional(carpeta))
                self.assertEqual(len(capturadas), 0)

            # Con TAREA.md existente pero fallo al parsear: emite RuntimeWarning
            (carpeta / "TAREA.md").write_text("# A1 — Prueba\n", encoding="utf-8")
            with (
                mock.patch.object(ficha, "leer_tarea", side_effect=ValueError("formato corrupto")),
                warnings.catch_warnings(record=True) as capturadas_err,
            ):
                warnings.simplefilter("always")
                self.assertIsNone(ficha.leer_tarea_opcional(carpeta))
                self.assertEqual(len(capturadas_err), 1)
                self.assertTrue(issubclass(capturadas_err[0].category, RuntimeWarning))
                self.assertIn("formato corrupto", str(capturadas_err[0].message))


class TestNombreEntregable(_BaseConEnvAislado):
    def test_nombre_entregable_individual_y_grupal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            # 1. Tarea individual estándar (usa SUFIJO_ARCHIVOS)
            t_ind = raiz / "A1_Individual"
            t_ind.mkdir()
            (t_ind / "TAREA.md").write_text(
                "# A1 — Individual\n\n- **Modalidad:** Individual\n- **Estudiante:** Ana Perez\n",
                encoding="utf-8",
            )
            self.assertEqual(
                apa_docx.nombre_entregable("A1_Individual", tarea=t_ind),
                "A1_Individual_Perez_Ana.docx",
            )

            # 2. Tarea individual con otro estudiante en TAREA.md
            t_otro = raiz / "A2_Otro"
            t_otro.mkdir()
            (t_otro / "TAREA.md").write_text(
                "# A2 — Otro\n\n- **Modalidad:** Individual\n- **Estudiante:** Carlos Lopez\n",
                encoding="utf-8",
            )
            self.assertEqual(
                apa_docx.nombre_entregable("A2_Otro", tarea=t_otro),
                "A2_Otro_Lopez_Carlos.docx",
            )

            # 3. Tarea grupal con grupo explícito en TAREA.md
            t_grp = raiz / "P2_Redes"
            t_grp.mkdir()
            (t_grp / "TAREA.md").write_text(
                "# P2 — Redes\n\n- **Modalidad:** Grupal\n- **Grupo:** Grupo 3\n"
                "- **Integrantes:** Ana Perez, Luis Gomez\n",
                encoding="utf-8",
            )
            self.assertEqual(
                apa_docx.nombre_entregable("P2_Redes", tarea=t_grp),
                "P2_Redes_Grupo_3.docx",
            )

            # 4. Tarea grupal sin grupo en TAREA.md -> fallback a GRUPO_DEFECTO
            t_grp_def = raiz / "P3_Seguridad"
            t_grp_def.mkdir()
            (t_grp_def / "TAREA.md").write_text(
                "# P3 — Seguridad\n\n- **Modalidad:** Grupal\n",
                encoding="utf-8",
            )
            self.assertEqual(
                apa_docx.nombre_entregable("P3_Seguridad", tarea=t_grp_def),
                "P3_Seguridad_Grupo_1.docx",
            )

            # 5. Override explícito de grupo por argumento
            self.assertEqual(
                apa_docx.nombre_entregable("P3_Seguridad", tarea=t_grp_def, grupo="Equipo Alfa"),
                "P3_Seguridad_Equipo_Alfa.docx",
            )


class TestPortadasWordML(_BaseConEnvAislado):
    def test_portada_apa7_individual_y_grupal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ruta_ind = Path(tmp) / "ind.docx"
            doc_ind, _, _ = apa_docx.nuevo_documento(
                titulo="Informe Individual",
                materia="Bases de Datos",
                salida=ruta_ind,
                modalidad="individual",
                formato="apa7",
            )
            apa_docx.guardar_documento(doc_ind, ruta_ind)
            leido_ind = Document(str(ruta_ind))
            textos_ind = [p.text for p in leido_ind.paragraphs if p.text.strip()]
            self.assertIn("Ana Perez", textos_ind)
            self.assertNotIn("Grupo 1", textos_ind)
            self.assertEqual(leido_ind.core_properties.author, "Ana Perez")

            ruta_grp = Path(tmp) / "grp.docx"
            doc_grp, _, _ = apa_docx.nuevo_documento(
                titulo="Informe Grupal",
                materia="Bases de Datos",
                salida=ruta_grp,
                modalidad="grupal",
                grupo="Grupo 2",
                integrantes=["Ana Perez", "Luis Gomez"],
                formato="apa7",
            )
            apa_docx.guardar_documento(doc_grp, ruta_grp)
            leido_grp = Document(str(ruta_grp))
            textos_grp = [p.text for p in leido_grp.paragraphs if p.text.strip()]
            self.assertIn("Grupo 2", textos_grp)
            self.assertIn("Ana Perez", textos_grp)
            self.assertIn("Luis Gomez", textos_grp)
            self.assertEqual(leido_grp.core_properties.author, "Ana Perez, Luis Gomez")

    def test_portada_institucional_y_paper_grupal(self) -> None:
        tema_inst = temas.TemaDocumental(
            nombre="demo_inst",
            estilo_portada="institucional",
        )
        doc_inst = formato_institucional.nuevo_documento_tematico(
            titulo="Auditoría de Red",
            subtitulo="Seguridad Informática",
            tema=tema_inst,
            modalidad="grupal",
            grupo="Grupo 5",
            integrantes=["Ana Perez", "Luis Gomez"],
        )
        texto_inst = "\n".join(p.text for p in doc_inst.paragraphs)
        self.assertIn("GRUPO 5 — INTEGRANTES:", texto_inst)
        self.assertIn("Ana Perez\nLuis Gomez", texto_inst)
        self.assertEqual(doc_inst.core_properties.author, "Ana Perez, Luis Gomez")

        doc_paper = formato_institucional.nuevo_documento_tematico(
            titulo="Preprint Colaborativo",
            subtitulo="Inteligencia Artificial",
            tema="paper",
            modalidad="grupal",
            grupo="Grupo 5",
            integrantes=["Ana Perez", "Luis Gomez"],
        )
        texto_paper = "\n".join(p.text for p in doc_paper.paragraphs)
        self.assertIn("Ana Perez, Luis Gomez (Grupo 5)", texto_paper)


class TestBackendsMultiMotor(_BaseConEnvAislado):
    def _crear_tarea_grupal(self, raiz: Path) -> Path:
        materia = raiz / "ia"
        tarea = materia / "P2_Arquitectura_Resiliente"
        tarea.mkdir(parents=True)
        (materia / "MATERIA.md").write_text(
            "# Inteligencia Artificial\n\n"
            "| Campo | Valor |\n|---|---|\n"
            "| Docente | Dra. María Torres |\n",
            encoding="utf-8",
        )
        (tarea / "TAREA.md").write_text(
            "# P2 — Arquitectura Resiliente\n\n"
            "- **Materia:** Inteligencia Artificial\n"
            "- **Tipo:** Práctica\n"
            "- **Modalidad:** Grupal\n"
            "- **Grupo:** Grupo 4\n"
            "- **Integrantes:** Ana Perez, Luis Gomez\n"
            "- **Fecha de entrega:** 2026-10-15\n"
            "- **Estado:** pendiente\n\n"
            "## Rúbrica\n\n"
            "| ID | Criterio | Puntaje | Dónde se cumple |\n"
            "|---|---|---|---|\n"
            "| C1 | Introducción | 10 | |\n",
            encoding="utf-8",
        )
        (tarea / "documento.md").write_text(MD_SIN_AUTORIA, encoding="utf-8")
        return tarea

    def test_markdown_docx_hereda_autoria_grupal_de_tarea(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tarea = self._crear_tarea_grupal(Path(tmp))
            doc_ir = ir_documento.parsear_archivo_markdown(tarea / "documento.md")

            salida_apa = tarea / "out_apa.docx"
            markdown_docx.compilar_ir_a_docx(doc_ir, salida=salida_apa, tema="apa7", tarea=tarea)
            leido = Document(str(salida_apa))
            textos = [p.text for p in leido.paragraphs if p.text.strip()]
            self.assertIn("Grupo 4", textos)
            self.assertIn("Ana Perez", textos)
            self.assertIn("Luis Gomez", textos)
            self.assertEqual(leido.core_properties.author, "Ana Perez, Luis Gomez")

    def test_latex_y_typst_heredan_autoria_grupal_y_docente_de_tarea(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tarea = self._crear_tarea_grupal(Path(tmp))
            doc_ir = ir_documento.parsear_archivo_markdown(tarea / "documento.md")

            tex_apa, _ = backend_latex.renderizar_latex(doc_ir, tema="apa7", tarea=tarea)
            self.assertIn("Grupo 4\\\\", tex_apa)
            self.assertIn("Ana Perez\\\\", tex_apa)
            self.assertIn("Luis Gomez\\\\", tex_apa)
            self.assertIn("Dra. María Torres\\\\", tex_apa)

            tex_paper, _ = backend_latex.renderizar_latex(doc_ir, tema="paper", tarea=tarea)
            self.assertIn("Ana Perez, Luis Gomez (Grupo 4)", tex_paper)

            typ_apa, _ = backend_typst.renderizar_typst(doc_ir, tema="apa7", tarea=tarea)
            self.assertIn("#align(center)[Grupo 4]", typ_apa)
            self.assertIn("#align(center)[Ana Perez]", typ_apa)
            self.assertIn("#align(center)[Luis Gomez]", typ_apa)
            self.assertIn("#align(center)[Dra. María Torres]", typ_apa)

            typ_paper, _ = backend_typst.renderizar_typst(doc_ir, tema="paper", tarea=tarea)
            self.assertIn("Ana Perez, Luis Gomez (Grupo 4)", typ_paper)


class TestCLIGrupalEIndividual(_BaseConEnvAislado):
    def test_cmd_tarea_y_cmd_generar_desde_md_nomenclatura_grupal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            materias = raiz / "materias"
            materia = materias / "redes"
            materia.mkdir(parents=True)
            (materia / "MATERIA.md").write_text(
                "# Redes Avanzadas\n\n| Carpeta | Entrega | Estado |\n|---|---|---|\n",
                encoding="utf-8",
            )
            plantillas_dir = Path(__file__).resolve().parents[2] / "plantillas"

            args_tarea = argparse.Namespace(
                materia="redes",
                codigo="P2",
                titulo="Seguridad BGP",
                tipo="P",
                enunciado=None,
                modalidad="grupal",
                grupal=True,
                grupo="Grupo 4",
                integrantes="Ana Perez, Luis Gomez",
                estudiante=None,
                formato="apa7",
            )
            comandos_gestion.cmd_tarea(
                args_tarea,
                materias,
                plantillas_dir,
                {"P": "Práctica"},
                lambda s: s.replace(" ", "_"),
                lambda _: "P",
                tareas_cli.rellenar,
                lambda p: str(p.relative_to(raiz)),
            )

            carpeta = materia / "P2_Seguridad_BGP"
            t_leida = ficha.leer_tarea(carpeta)
            self.assertTrue(t_leida.es_grupal)
            self.assertEqual(t_leida.grupo, "Grupo 4")
            self.assertEqual(t_leida.integrantes, ["Ana Perez", "Luis Gomez"])

            # Agregar rúbrica y documento.md para probar `generar --desde-md` en docx y latex
            tarea_txt = (carpeta / "TAREA.md").read_text(encoding="utf-8")
            tarea_txt = tarea_txt.replace(
                "| ID | Criterio | Puntaje | Dónde se cumple |\n|---|---|---|---|\n",
                "| ID | Criterio | Puntaje | Dónde se cumple |\n|---|---|---|---|\n| C1 | Introducción | 10 | |\n",
            )
            (carpeta / "TAREA.md").write_text(tarea_txt, encoding="utf-8")
            (carpeta / "documento.md").write_text(MD_SIN_AUTORIA, encoding="utf-8")

            # 1. Motor DOCX (--desde-md --sin-pdf)
            args_gen_docx = argparse.Namespace(
                tarea=str(carpeta),
                desde_md=True,
                tema="apa7",
                citas=None,
                motor="docx",
                verificar_citas=False,
                sin_pdf=True,
            )
            with self.assertRaises(SystemExit) as cm_docx:
                comandos_documentales.cmd_generar(
                    args_gen_docx,
                    lambda _: carpeta,
                    lambda: "python",
                    lambda p: p.name,
                    lambda _docs, _r: 0,
                    raiz,
                )
            self.assertEqual(cm_docx.exception.code, 0)
            self.assertTrue((carpeta / "P2_Seguridad_BGP_Grupo_4.docx").is_file())

            # 2. Motor LaTeX (--desde-md --motor latex --sin-pdf)
            args_gen_tex = argparse.Namespace(
                tarea=str(carpeta),
                desde_md=True,
                tema="apa7",
                citas=None,
                motor="latex",
                verificar_citas=False,
                sin_pdf=True,
            )
            with self.assertRaises(SystemExit) as cm_tex:
                comandos_documentales.cmd_generar(
                    args_gen_tex,
                    lambda _: carpeta,
                    lambda: "python",
                    lambda p: p.name,
                    lambda _docs, _r: 0,
                    raiz,
                )
            self.assertEqual(cm_tex.exception.code, 0)
            tex_path = carpeta / "P2_Seguridad_BGP_Grupo_4.tex"
            self.assertTrue(tex_path.is_file())
            tex_txt = tex_path.read_text(encoding="utf-8")
            self.assertIn("Grupo 4\\\\", tex_txt)
            self.assertIn("Ana Perez\\\\", tex_txt)
            self.assertIn("Luis Gomez\\\\", tex_txt)

    def test_grupo_excluido_en_tarea_nuevo_documento_y_nombre_entregable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp) / "P4_Sin_Grupo"
            carpeta.mkdir()
            (carpeta / "TAREA.md").write_text(
                "# P4 — Sin Grupo\n\n- **Modalidad:** Grupal\n- **Grupo:** N/A\n"
                "- **Integrantes:** Ana Perez, Luis Gomez\n",
                encoding="utf-8",
            )
            t_leida = ficha.leer_tarea(carpeta)
            self.assertTrue(t_leida.grupo_excluido)
            self.assertIsNone(t_leida.grupo)

            # No debe heredar GRUPO_DEFECTO ("Grupo 1") ni en nombre ni en portada
            nombre_arch = apa_docx.nombre_entregable("P4_Sin_Grupo", tarea=carpeta)
            self.assertEqual(nombre_arch, "P4_Sin_Grupo_Perez_Ana.docx")

            ruta_apa = carpeta / "apa.docx"
            doc_apa, _, _ = apa_docx.nuevo_documento(
                titulo="Trabajo Sin Grupo",
                materia="Redes",
                salida=ruta_apa,
                tarea=carpeta,
                formato="apa7",
            )
            apa_docx.guardar_documento(doc_apa, ruta_apa)
            texto_apa = "\n".join(p.text for p in Document(str(ruta_apa)).paragraphs)
            self.assertNotIn("Grupo 1", texto_apa)
            self.assertIn("Ana Perez", texto_apa)
            self.assertIn("Luis Gomez", texto_apa)

            ruta_paper = carpeta / "paper.docx"
            doc_paper, _, _ = apa_docx.nuevo_documento(
                titulo="Paper Sin Grupo",
                materia="Redes",
                salida=ruta_paper,
                tarea=carpeta,
                formato="paper",
            )
            apa_docx.guardar_documento(doc_paper, ruta_paper)
            texto_paper = "\n".join(p.text for p in Document(str(ruta_paper)).paragraphs)
            self.assertNotIn("Grupo 1", texto_paper)

            # modalidad="individual" limpia grupo residual
            es_grp, grp, _ = ficha.normalizar_autoria(modalidad="individual", grupo="Grupo 9")
            self.assertFalse(es_grp)
            self.assertIsNone(grp)

    def test_cmd_tarea_rechaza_path_traversal_en_codigo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            materias = raiz / "materias"
            materia = materias / "redes"
            materia.mkdir(parents=True)
            (materia / "MATERIA.md").write_text("# Redes\n", encoding="utf-8")
            plantillas_dir = Path(__file__).resolve().parents[2] / "plantillas"

            for codigo_malo in ("../escape", "A1/B2", "A1\\B2", ".."):
                args_malo = argparse.Namespace(
                    materia="redes",
                    codigo=codigo_malo,
                    titulo="Intento",
                    tipo=None,
                    enunciado=None,
                    modalidad="individual",
                    grupal=False,
                    grupo=None,
                    integrantes=None,
                    estudiante=None,
                    formato="apa7",
                )
                with self.assertRaises(SystemExit):
                    comandos_gestion.cmd_tarea(
                        args_malo,
                        materias,
                        plantillas_dir,
                        {"A": "Actividad"},
                        lambda s: s.replace(" ", "_"),
                        lambda _: "A",
                        tareas_cli.rellenar,
                        lambda p: str(p.relative_to(raiz)),
                    )


if __name__ == "__main__":
    unittest.main()
