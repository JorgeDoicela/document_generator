# Registro de Cambios (Changelog)

Todos los cambios relevantes de **document_generator** se documentan en este archivo siguiendo [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y [Versionado Semántico](https://semver.org/lang/es/).

## [Unreleased]

### Añadido
- Documentación técnica de backends científicos (`docs/02-motores-documentales/05-backends-cientificos-latex-typst.md`) y de la suite de pruebas, cobertura, ejemplos y CI/CD (`docs/04-infraestructura-y-portabilidad/05-pruebas-y-ci-cd.md`).
- Cobertura documental completa de todos los símbolos públicos de `plantillas/`, variables de entorno, fachada lazy PEP 562, utilidades OpenXML y capa multiplataforma `plataforma.py`.

### Corregido
- Tipado estricto `ResultadoAuditoriaPdf(TypedDict)` en `plantillas/cli/servicio_pdf.py` para resolver los errores de `mypy` en `auditar_pdf_visual()`.

## [1.0.0] - 2026-11-28

### Añadido
- Reorganización modular de `plantillas/` y `tests/` en subpaquetes simétricos por dominio (`nucleo/`, `wordml/`, `backends/`, `estilos/`, `auditoria/`, `graficos/`, `cli/` e `integracion/`), manteniendo compatibilidad total vía fachada pública lazy PEP 562 en `plantillas/__init__.py`.
- Presets oficiales integrados `apa7` y `paper` (alias `arxiv`, `preprint`) y soporte extensible de temas `theme.json` en `themes/` y `themes/local/`.
- Extractor automático de temas desde `.docx` y `.pdf` (`plantillas/estilos/extractor_tema.py`), incluyendo geometría de página (`ancho_pagina`, `alto_pagina`) y detección de `estilo_portada`.
- Compilador declarativo multi-backend en dos fases (`plantillas/nucleo/ir_documento.py` -> `plantillas/wordml/markdown_docx.py`, `plantillas/backends/backend_latex.py`, `plantillas/backends/backend_typst.py`) seleccionable vía `--motor docx|latex|typst` (presets `paper`, `ieee` 2 columnas y `apa7`, con exportación `.tex`/`.typ` + `.bib` y extras `typst`/`scientific`).
- Auditoría de rúbricas y verificación real de citas agnósticas del motor sobre `DocumentoIR` (`comprobar.analizar_ir()`, `comprobar.comprobar_ir()`, `comprobar.buscar_artefacto()`, `verificador_citas.verificar_ir()` y `verificar_markdown()`), integradas en `generar`, `compilar`, `comprobar`, `auditar`, `marcar`, `estado` y `verificar-citas` para `.docx`, `.tex` y `.typ`.
- Compilador declarativo Markdown + frontmatter YAML (`plantillas/wordml/markdown_docx.py`) y vistas previas / catálogo visual (`plantillas/estilos/preview_tema.py`).
- Verificador real de citas bibliográficas contra Crossref, OpenAlex, OpenLibrary y HTTP (`plantillas/auditoria/verificador_citas.py`) con cliente HTTP inyectable.
- Módulos desacoplados `plantillas/nucleo/bibliografia.py` (APA 7, IEEE, Vancouver), `plantillas/wordml/openxml_utils.py` (helpers OpenXML idempotentes) y `plantillas/wordml/tablas_docx.py` (tablas y bloques de código WordML sin dependencia de Pillow).
- Resolución dinámica de raíz y `.env` (`DOCUMENT_GENERATOR_HOME` / `archivo_env()`) para compatibilidad con instalaciones wheel estándar (`pip install .`).
- Helper unificado `ficha.normalizar_autoria()` compartido entre `apa_docx` y `formato_institucional`, y reglas de resaltado configurables en `visual.renderizar_terminal()`.
- Marcador PEP 561 (`plantillas/py.typed`), `plantillas.__version__`, `package-data` en `pyproject.toml`, extras opcionales (`visual`, `yaml`) y reporte de cobertura (`coverage`) en CI.
- Política de seguridad (`SECURITY.md`) y verificación de ejemplos reproducibles en CI.

### Corregido
- Resolución dinámica `__getattr__` de constantes `.env` en `plantillas/wordml/apa_docx.py` mediante `if TYPE_CHECKING:`.
- Carga perezosa (lazy imports) por subcomando en `plantillas/tareas.py` para permitir ejecutar `tareas verificar` sin dependencias opcionales instaladas.
- Herencia de nombre por carpeta, resolución de alias en `hereda`, validación RGB (0–255) y aviso de claves desconocidas en `plantillas/estilos/temas.py`.
- Conversión de `\frac` y `\sqrt` en `plantillas/wordml/omml.py` alineada con el auditor `plantillas/auditoria/comprobar.py`.
- Conteo de citas IEEE/Vancouver en `auditar` y chequeo de frescura para `documento.md` en `plantillas/auditoria/comprobar.py`.
- Aislamiento de perfil LibreOffice por ejecución en `plantillas/cli/servicio_pdf.py` para conversiones PDF concurrentes seguras.
- Validación estricta contra path traversal en `cmd_materia` y target `make setup` nativo en Windows PowerShell (`Makefile`).
