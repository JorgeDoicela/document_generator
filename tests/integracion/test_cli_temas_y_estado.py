# -*- coding: utf-8 -*-
"""Pruebas unitarias para los controladores CLI `comandos_temas` y `tablas` (`estado`)."""
from __future__ import annotations

import argparse
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from plantillas.cli import comandos_temas, tablas
from plantillas.estilos import temas as temas_mod


class TestComandosTemasYEstilos(unittest.TestCase):
    def test_cmd_temas_lista_presets(self) -> None:
        args = argparse.Namespace(
            preview=None,
            extraer=None,
            crear=None,
            base="apa7",
            local=False,
            compartido=False,
            nombre=None,
        )
        buf = io.StringIO()
        with redirect_stdout(buf):
            comandos_temas.cmd_temas(args, Path("."), lambda p: str(p))
        salida = buf.getvalue()
        self.assertIn("apa7", salida)
        self.assertIn("paper", salida)

    def test_cmd_temas_crear_molde_y_preview_sin_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            temas_dir = raiz / "themes"
            locales_dir = temas_dir / "local"
            locales_dir.mkdir(parents=True)
            with (
                mock.patch.object(temas_mod, "DIR_TEMAS", temas_dir),
                mock.patch.object(temas_mod, "DIR_TEMAS_LOCALES", locales_dir),
            ):
                args_crear = argparse.Namespace(
                    preview=None,
                    extraer=None,
                    crear="Mi Universidad",
                    base="apa7",
                    local=True,
                    compartido=False,
                    nombre=None,
                )
                buf = io.StringIO()
                with redirect_stdout(buf):
                    comandos_temas.cmd_temas(args_crear, raiz, lambda p: p.name)
                self.assertIn("Molde de tema creado", buf.getvalue())
                self.assertTrue((locales_dir / "mi-universidad" / "theme.json").is_file())

                out_prev = raiz / "preview_out.docx"
                args_prev = argparse.Namespace(
                    preview="apa7",
                    salida=str(out_prev),
                    citas="apa7",
                    sin_pdf=True,
                    extraer=None,
                    crear=None,
                )
                buf_prev = io.StringIO()
                with redirect_stdout(buf_prev):
                    comandos_temas.cmd_temas(args_prev, raiz, lambda p: p.name)
                self.assertIn("Vista previa DOCX", buf_prev.getvalue())
                self.assertTrue(out_prev.is_file())

    def test_cmd_estilos_texto_y_catalogo_sin_pdf(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            comandos_temas.cmd_estilos(
                argparse.Namespace(catalogo=False, tema="apa7", salida=None, sin_pdf=True),
                Path("."),
                lambda p: str(p),
            )
        salida = buf.getvalue()
        self.assertIn("apa7", salida)
        self.assertIn("ieee", salida)

        with tempfile.TemporaryDirectory() as tmp:
            out_cat = Path(tmp) / "catalogo.docx"
            buf_cat = io.StringIO()
            with redirect_stdout(buf_cat):
                comandos_temas.cmd_estilos(
                    argparse.Namespace(catalogo=True, tema="apa7", salida=str(out_cat), sin_pdf=True),
                    Path(tmp),
                    lambda p: p.name,
                )
            self.assertIn("Catálogo visual DOCX", buf_cat.getvalue())
            self.assertTrue(out_cat.is_file())


class TestCmdEstado(unittest.TestCase):
    def test_cmd_estado_muestra_pendientes_y_filtra_entregadas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            materias = Path(tmp) / "materias"
            mat = materias / "redes"
            t1 = mat / "A1_Pendiente"
            t2 = mat / "A2_Entregada"
            t1.mkdir(parents=True)
            t2.mkdir(parents=True)
            (mat / "MATERIA.md").write_text("# Redes\n", encoding="utf-8")
            (t1 / "TAREA.md").write_text(
                "# A1 — Pendiente\n\n- **Estado:** pendiente\n- **Fecha de entrega:** 2026-12-20\n\n"
                "## Rúbrica\n\n| ID | Criterio | Puntaje | Dónde se cumple |\n|---|---|---|---|\n"
                "| C1 | Intro | 10 | |\n",
                encoding="utf-8",
            )
            (t2 / "TAREA.md").write_text(
                "# A2 — Entregada\n\n- **Estado:** entregada\n- **Fecha de entrega:** 2026-12-01\n",
                encoding="utf-8",
            )

            buf = io.StringIO()
            with redirect_stdout(buf):
                tablas.cmd_estado(argparse.Namespace(materia=None, todas=False), materias)
            out_pend = buf.getvalue()
            self.assertIn("A1_Pendiente", out_pend)
            self.assertNotIn("A2_Entregada", out_pend)
            self.assertIn("1 criterios, sin entregable", out_pend)

            buf_all = io.StringIO()
            with redirect_stdout(buf_all):
                tablas.cmd_estado(argparse.Namespace(materia="redes", todas=True), materias)
            out_all = buf_all.getvalue()
            self.assertIn("A1_Pendiente", out_all)
            self.assertIn("A2_Entregada", out_all)


if __name__ == "__main__":
    unittest.main()
