# Pruebas Unitarias, Cobertura y Pipeline CI/CD

Este documento detalla la organización de la suite de pruebas automatizadas (`tests/`), las reglas de aislamiento del entorno de pruebas, las validaciones de calidad estática y el pipeline de Integración Continua (GitHub Actions).

---

## 1. Arquitectura de la Suite de Pruebas (`tests/`)

La suite se ejecuta con la biblioteca estándar `unittest` y replica de forma simétrica la organización por dominios del paquete `plantillas/`:

| Subpaquete / Archivo | Dominio Verificado | Cobertura Principal |
|---|---|---|
| `tests/auditoria/test_modalidad_y_equipos.py` | `ficha.py`, `apa_docx.py`, `formato_institucional.py` | Precedencia de autoría (argumento/YAML > `TAREA.md` > `.env`), modalidades individual/grupal, placeholders excluidos y sub-viñetas de integrantes. |
| `tests/auditoria/test_verificador_citas.py` | `verificador_citas.py` | Verificación de DOIs (Crossref), URLs (HTTP), obras sin DOI (OpenAlex/OpenLibrary), detección de DOIs reciclados y cliente HTTP inyectable (`fetcher`). |
| `tests/backends/test_ir_y_backends.py` | `ir_documento.py`, `backend_latex.py`, `backend_typst.py`, `comprobar.py` | Parseo Markdown/YAML a `DocumentoIR`, generación `.tex`/`.typ` + `.bib`, presets `paper`/`ieee`/`apa7` y auditoría agnóstica `comprobar_ir()`. |
| `tests/estilos/test_markdown_citas_preview.py` | `markdown_docx.py`, `bibliografia.py`, `preview_tema.py` | Compilación Markdown→DOCX, estilos de citación `apa7`/`ieee`/`vancouver`, vistas previas y catálogo comparativo de estilos. |
| `tests/estilos/test_temas_y_motores.py` | `temas.py`, `extractor_tema.py`, `formato_institucional.py`, `motor_base.py` | Carga de presets y `theme.json`, herencia y validación RGB, extracción automática desde `.docx`/`.pdf` y registro de motores. |
| `tests/graficos/test_visual.py` | `visual.py`, `tablas_docx.py` | Sanitización ANSI/mojibake, renderizado de terminales 300 DPI (`light`/`dark`), tarjetas académicas sobrias, flechas y tablas fijas `apa`/`grid`. |
| `tests/nucleo/test_plataforma.py` | `plataforma.py`, `config.py` | Resolución de rutas, UTF-8 en consola/subprocesos, detección de LibreOffice/LaTeX/Typst, caché por SO y resolución de fuentes. |
| `tests/wordml/test_omml_y_calidad.py` | `omml.py`, `bloques.py`, `apa_docx.py`, `comprobar.py` | Conversión LaTeX→Unicode→OMML (`\frac`, `\sqrt`, segmentación > 75 car.), cero fugas Markdown/LaTeX, bloques editoriales y auditoría estética XML. |
| `tests/integracion/test_kit.py` | Pipeline completo | Creación de materias/tareas, importación de rúbricas `.docx`/`.pdf`, esqueletos ponderados, generación, comprobación y marcado de estado. |
| `tests/integracion/test_cli_temas_y_estado.py` | `tareas.py`, `cli/*` | Subcomandos `temas`, `estilos`, `estado`, `auditar`, `verificar` y validación anti *path traversal*. |
| `tests/integracion/test_estres_multi_motor.py` | `docx` + `latex` + `typst` | Compilación, auditoría y consistencia de entregables simultáneos en los tres motores con datos de prueba completos. |
| `tests/test_mejoras_raiz.py` | Fachada `plantillas` y empaquetado | Re-exportaciones PEP 562, versión `__version__`, resolución dinámica `DOCUMENT_GENERATOR_HOME` y contratos transversales. |

---

## 2. Reglas de Aislamiento en Pruebas

1. **Cero efectos sobre el workspace real:** todas las pruebas operan sobre directorios temporales (`tempfile.TemporaryDirectory`) y nunca modifican `materias/`, `themes/local/` ni `.env`.
2. **Cero copias a Descargas:** `servicio_pdf.convertir_pdf()` detecta automáticamente `"unittest" in sys.modules`, `PYTEST_CURRENT_TEST` o rutas temporales (`plataforma.es_ruta_temporal()`) para desactivar la copia a la carpeta de Descargas y la salida de auditoría visual innecesaria en pruebas.
3. **Pruebas deterministas sin dependencia de red:** `verificador_citas.py` inyecta un `fetcher` simulado en `test_verificador_citas.py`, garantizando ejecución determinista y offline en CI.

---

## 3. Comandos Locales de Verificación

Desde la raíz del repositorio (con `pip install -e ".[dev]"` instalado en `.venv`):

```bash
# Linux / macOS
make lint
make typecheck
make test
make check-all

# Windows (PowerShell) sin Make
.\.venv\Scripts\ruff.exe check plantillas tests examples
.\.venv\Scripts\python.exe -m mypy plantillas
.\.venv\Scripts\python.exe -m unittest -v

# Reporte de cobertura local
.\.venv\Scripts\python.exe -m coverage run --source=plantillas -m unittest
.\.venv\Scripts\python.exe -m coverage report --omit="plantillas/tarea/*"
```

---

## 4. Pipeline de Integración Continua (`.github/workflows/tests.yml`)

Cada `push` y `pull_request` ejecuta una matriz de 4 entornos en GitHub Actions (`fail-fast: false`):

| Sistema Operativo | Versiones de Python | LibreOffice Headless | Etapas Ejecutadas |
|---|---|---|---|
| `ubuntu-latest` | `3.10`, `3.13` | Instalado en `ubuntu-latest` + Python `3.13` (`libreoffice-writer`) | `ruff` → `mypy` → `coverage` + `unittest -v` → verificación de `examples/` |
| `windows-latest` | `3.10`, `3.13` | No requerido (pruebas unitarias multiplataforma + verificación DOCX/IR) | `ruff` → `mypy` → `coverage` + `unittest -v` → verificación de `examples/` |

### Etapas del Workflow:

```mermaid
flowchart LR
    A["Checkout + Setup Python\n(3.10 / 3.13)"] --> B["pip install -e '.[dev]'"]
    B --> C["ruff check\nplantillas tests examples"]
    C --> D["mypy plantillas"]
    D --> E["coverage run -m unittest -v\n+ coverage report"]
    E --> F["Verificación de examples/\n(ejemplo_completo + ejemplo_markdown)"]
```

1. **Lint (`ruff`):** aplica reglas `E`, `W`, `F`, `I`, `B` (longitud 100, `E501` ignorado, `known-first-party = ["plantillas"]`) sobre `plantillas`, `tests` y `examples`.
2. **Tipado estático (`mypy`):** valida `plantillas` bajo `python_version = "3.10"`, `warn_return_any = true` y `check_untyped_defs = true`.
3. **Pruebas y cobertura (`coverage` + `unittest`):** ejecuta la suite completa (193 pruebas) con `PYTHONUTF8=1` y emite el reporte de cobertura excluyendo la plantilla de scaffolding `plantillas/tarea/*`.
4. **Verificación de ejemplos reproducibles:** ejecuta `examples/ejemplo_completo/generar_documento.py`, audita su resultado con `tareas comprobar` y compila `examples/ejemplo_markdown/documento.md --sin-pdf`.

---

## 5. Ejemplos Reproducibles (`examples/`)

El repositorio incluye dos proyectos de referencia autocontenidos que se ejecutan en cada corrida de CI para validar regresiones de extremo a extremo:

| Directorio | Flujo Demostrado | Archivos Clave |
|---|---|---|
| `examples/ejemplo_completo/` | Generación programática en Python con portada, rúbrica `TAREA.md`, citas APA 7, tablas y auditoría `tareas comprobar`. | `TAREA.md`, `generar_documento.py` |
| `examples/ejemplo_markdown/` | Compilación declarativa Markdown/YAML con frontmatter, citas IEEE, ecuaciones OMML y auditoría de rúbrica. | `TAREA.md`, `documento.md` |

Para las convenciones de contribución y requisitos de Pull Request, consulta [CONTRIBUTING.md](../../CONTRIBUTING.md).

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
