# document_generator — Framework Documental Multi-Propósito (Rubric-Driven)

Framework programático en Python para la generación, estructuración y auditoría estática de **documentos académicos, artículos científicos y entregables profesionales** bajo los presets oficiales **APA 7.ª edición (`apa7`)** y **Preprint Científico (`paper`, alias `arxiv`/`preprint`)**, además de **temas personalizados vía JSON (`theme.json`)** en formato **WordML (`.docx`)** y **PDF vectorial**.

El principio rector del sistema es determinista: los criterios de evaluación o requisitos del documento gobiernan la estructura, y un auditor estático verifica el XML resultante antes de entregarlo.

> **Nota de procedencia:** Este proyecto nace como una derivación y extensión adaptada a partir de [rubric-driven](https://github.com/JosephBano/rubric-driven), creado originalmente por **Joseph Andrés Baño Naranjo** bajo licencia MIT. Consulta la sección [Origen del Proyecto y Adaptaciones](#origen-del-proyecto-y-adaptaciones) para el detalle técnico de los cambios incorporados.

---

## Capacidades Principales

1. **Presets Oficiales (`apa7` y `paper`) y Sistema de Temas JSON (`plantillas/estilos/temas.py`, `plantillas/wordml/formato_institucional.py`, `plantillas/wordml/apa_docx.py`):**
   - **Preset oficial `apa7`:** norma APA 7.ª edición (papel US Letter, Times New Roman 12 pt, doble espacio, márgenes de 1", encabezados niveles 1–5, citas en bloque, apéndices, control de viudas/huérfanas, paginación superior derecha en Times New Roman 12 pt y tablas de 3 líneas).
   - **Preset oficial `paper` (alias `arxiv`, `preprint`):** artículo científico moderno a una columna (papel A4 `8.27" × 11.69"`, Georgia 11 pt, interlineado `1.24`, cabecera directa en página 1 con título 20 pt, autores, afiliación, resumen en negrita y divisor horizontal, encabezado corriente desde página 2 y tablas *booktabs* de 3 líneas).
   - **Temas institucionales/personalizados (`theme.json`):** configura colores, tipografía, geometría de página, modo de portada (`portada` o `articulo`), interlineado, márgenes, encabezados, logos y banners sin tocar Python, o extráelos automáticamente desde cualquier `.docx` o `.pdf` con `./tareas temas --extraer`. Los temas privados se guardan en `themes/local/` (ignorados por Git).
2. **Ingeniería OpenXML de Alta Fidelidad (`omml.py`, `bloques.py`, `visual.py`):**
   - **Ecuaciones matemáticas OMML vectoriales (`omml.py`):** convierte expresiones y comandos LaTeX a Unicode + XML OMML (`<m:oMathPara>`) compatible con Microsoft Word y LibreOffice (sin caracteres rotos ni desbordes horizontales).
   - **Bloques editoriales universales (`bloques.py`):** texto enriquecido Markdown (`**negrita**`, `*cursiva*`, `` `código inline` ``, superíndices/subíndices), párrafos estructurados sin estiramiento tipográfico, resúmenes ejecutivos con palabras clave, índices automáticos nativos (TOC), metadatos Core Properties y figuras con pies idempotentes.
   - **Tablas con layout fijo (`w:tblLayout="fixed"`):** soporte nativo para estilo **APA 7** (3 líneas horizontales) y **Grid** (cuadrícula completa), con anchos proporcionales y repetición de cabeceras en saltos de página.
   - **Renderizadores visuales a 300 DPI (`visual.py`):** capturas sintéticas de terminal CLI (temas `Dark` y `Light`), bloques de código estilizados y tarjetas académicas sobrias.
3. **Entrada Declarativa Markdown/YAML y Citación Multi-Estilo (`markdown_docx.py`, `apa_docx.py`, `preview_tema.py`):**
   - Compila archivos Markdown con frontmatter YAML directamente a `.docx`/`.pdf` (`./tareas compilar documento.md`) conservando marcadores de rúbrica (`{#C1}`), ecuaciones OMML (`$$ ... $$`), tablas, código y citas declarativas (`[@clave]`, `@clave`).
   - Soporta citación y referencias en **APA 7**, **IEEE numérico (`[1]`)** y **Vancouver (`(1)`)**, con auditoría estática biyectiva automática en `comprobar.py`.
   - Genera muestras visuales rápidas de cualquier tema o de todos los temas con `./tareas temas --preview <tema|todos>`.
4. **Pipeline Guiado por Rúbricas y Auditoría Estática (`rubrica.py`, `esqueleto.py`, `comprobar.py`):**
   - Importa rúbricas automáticamente desde `.docx`, `.pdf` (incluidas tablas partidas entre páginas) o `TAREA.md` y genera esqueletos ponderados por puntaje.
   - Audita el entregable a nivel XML/IR: cobertura del 100% de criterios (`w:bookmarkStart`), proporcionalidad de palabras, correspondencia biyectiva entre citas y referencias (APA 7 con soporte de apellidos compuestos, IEEE y Vancouver), detección de fugas LaTeX/Markdown y prevención de defectos visuales.
5. **Ecosistema de Agentes IA (`.agents/`):**
   - Incluye reglas (`AGENTS.md`) y 5 skills especializadas (`.agents/skills/`) para flujos asistidos por IA en análisis de consignas, rigor académico, ingeniería OpenXML, laboratorios técnicos y publicación científica/técnica multi-backend (`docx`, `latex`, `typst`).
6. **Privacidad por Diseño:**
   - El workspace personal del usuario (`materias/*`), los temas privados (`themes/local/*`) y las vistas previas (`themes/.previews/*`) conservan únicamente sus archivos `.gitkeep` en Git y su contenido queda excluido junto con `.env` por defecto.

---

## Inicio Rápido Multiplataforma

### Requisitos Previos
- **Python 3.10+** (probado en Python 3.10 a 3.13 en Linux, macOS y Windows).
- **Git**.
- **Motores de exportación PDF (opcionales según el `--motor` elegido):**

| Motor | Archivo fuente (siempre funciona sin extras) | Compilador PDF opcional | Instalación rápida por SO | Comportamiento si no está instalado (fallback) |
|---|---|---|---|---|
| `docx` (defecto) | `.docx` editable | **LibreOffice** (`soffice`) | Windows: `winget install TheDocumentFoundation.LibreOffice`<br>macOS: `brew install --cask libreoffice`<br>Linux: `sudo apt install libreoffice` | Genera `.docx` válido y audita rúbrica; avisa al intentar exportar `.pdf` (usa `--sin-pdf` para omitir). |
| `typst` | `.typ` + `_referencias.bib` | **Typst** (`python:typst` o CLI) | Todos los SO: `pip install -e ".[typst]"` (~30 MB, compila PDF en milisegundos) | Exporta `.typ` + `.bib` listos, audita rúbrica y muestra `[aviso]` con el comando de instalación (código de salida `0`). |
| `latex` | `.tex` + `_referencias.bib` | **`xelatex`** (TinyTeX / TeX Live / MiKTeX) o `tectonic` | Multiplataforma recomendado: **TinyTeX** (~100 MB, 100% offline/CTAN)<br>Windows alt.: `winget install MiKTeX.MiKTeX`<br>Linux alt.: `sudo apt install texlive-xetex texlive-lang-spanish` | Fallback automático en cadena (`xelatex` → `lualatex` → `pdflatex` → `tectonic`); si falta compilador, exporta `.tex` + `.bib` para Overleaf/arXiv con `[aviso]` (`exit 0`). |

> Ejecuta `./tareas verificar` (o `.\tareas.ps1 verificar` en Windows) para diagnosticar en un solo paso qué motores tienes disponibles en tu equipo y cómo instalar los opcionales.

### Linux y macOS
```bash
git clone https://github.com/JorgeDoicela/document_generator.git && cd document_generator
./setup.sh
cp .env.example .env      # editar con tus datos
./tareas verificar
./tareas temas
```

### Windows (PowerShell o CMD)
```powershell
.\setup.ps1
Copy-Item .env.example .env
.\tareas.ps1 verificar
.\tareas.ps1 temas
```

### Probar los Ejemplos Reproducibles en 1 Comando
```bash
# Ejemplo programático (Python -> DOCX)
python examples/ejemplo_completo/generar_documento.py
./tareas comprobar examples/ejemplo_completo

# Ejemplo declarativo (Markdown/YAML -> DOCX con citas IEEE y OMML)
./tareas compilar examples/ejemplo_markdown/documento.md --sin-pdf
```

---

## Uso Rápido como Generador de Documentos

### 1. Generar cualquier tipo de documento desde Python
```python
from plantillas import bloques, formato_institucional as inst, omml

doc = inst.nuevo_documento_tematico(
    titulo="Arquitectura de Microservicios",
    subtitulo="Especificación Técnica — RFC-01",
    tema="apa7",             # apa7 | paper | nombre_tema | ruta/theme.json
    incluir_indice=True,
)
bloques.resumen_ejecutivo(doc, "Resumen ejecutivo del documento.", palabras_clave=["APA 7", "OpenXML"])
inst.titulo_seccion(doc, "1. Modelo Matemático", nivel=1, criterios="C1")
omml.formula_bloque(doc, r"\forall x \in \mathcal{S} : \text{Latencia}(x) \leq 50\text{ ms}", "Ecuación 1.")
inst.guardar_documento(doc, "informe_apa7.docx")
```

### 2. Extraer o crear tu propio tema institucional o corporativo
```bash
# Extraer automáticamente tipografía, márgenes, colores e imágenes desde cualquier .docx o .pdf oficial
./tareas temas --extraer enunciado/plantilla.pdf --nombre mi-universidad

# O crear un molde manual en themes/local/ (ignorado por Git)
./tareas temas --crear mi-universidad --base apa7 --local
```
El comando `--extraer` analiza el OpenXML de archivos `.docx` o la geometría, tipografía, trazos vectoriales e imágenes de archivos `.pdf` (incluyendo encabezados compuestos) y genera `themes/local/mi-universidad/theme.json` con sus activos gráficos listos para usar con `tema="mi-universidad"`.

### 3. Flujo Completo Guiado por Rúbricas
```bash
./tareas materia ingenieria-software "Ingeniería de Software"
./tareas tarea ingenieria-software A1 "Arquitectura Limpia"
./tareas rubrica materias/ingenieria-software/A1_Arquitectura_Limpia --importar enunciado/rubrica.pdf
./tareas esqueleto materias/ingenieria-software/A1_Arquitectura_Limpia
./tareas generar materias/ingenieria-software/A1_Arquitectura_Limpia
./tareas estado
```

---

## Modos de Uso: Local sin IA, Suscripción o API Key (BYOK)

`document_generator` **no requiere ninguna API key ni suscripción para funcionar**: todo el motor documental (`docx`, `latex`, `typst`), la extracción de temas (`.docx`/`.pdf`), la importación de rúbricas y la verificación de citas son 100% locales. Si deseas combinarlo con un agente de IA, el repositorio soporta tres modalidades:

| Modalidad | Cómo funciona | Herramientas compatibles |
|---|---|---|
| **100% Local (sin IA)** | Redactas manualmente en `documento.md` o `generar_documento.py` y compilas con `./tareas`. Costo $0. | Cualquier editor de texto y terminal. |
| **Harness con suscripción** | Usas el repositorio desde un IDE/CLI agéntico con plan mensual; el agente lee `.agents/AGENTS.md` y `.agents/skills/` y opera `./tareas`. | Antigravity IDE (lectura automática de `.agents/`), Claude Code (Pro/Max), Cursor, Windsurf. |
| **Harness BYOK (API key, pago por token)** | Sin suscripción mensual: instalas un harness compatible con *Bring Your Own Key*, configuras tu API key de **DeepSeek**, **Claude (Anthropic)**, **Gemini** u **OpenRouter** y le indicas al iniciar que siga `.agents/AGENTS.md` y `.agents/skills/`. | OpenCode, Claude Code (`ANTHROPIC_API_KEY`), Cline / Roo Code (VS Code), Gemini CLI (`GEMINI_API_KEY`). |

Consulta la guía completa de harnesses, proveedores y seguridad de claves en [04. Agentes, Harnesses y API Keys](docs/04-infraestructura-y-portabilidad/04-agentes-harnesses-y-api-keys.md).

---

## Referencia de Comandos CLI

| Comando | Descripción |
|---|---|
| `./tareas verificar` | Comprueba entorno (`.venv`, dependencias incluyendo `pymupdf`, `.env`, LibreOffice, motores opcionales `latex`/`typst` y Git). |
| `./tareas temas [--crear NOMBRE] [--extraer ARCHIVO] [--preview TEMA\|todos]` | Lista presets/temas, crea un molde `theme.json`, extrae formato desde un `.docx` o `.pdf`, o genera vista previa visual. |
| `./tareas estilos [--catalogo] [--tema TEMA] [--sin-pdf]` | Lista todos los estilos elegibles (tablas, terminales, código, citas, temas y portadas) o genera su muestrario visual en PDF. |
| `./tareas compilar <archivo.md> [--motor docx\|latex\|typst] [--tema TEMA] [--citas apa7\|ieee\|vancouver] [--verificar-citas] [--sin-pdf]` | Compila Markdown/YAML a `.docx`/`.pdf` (WordML), `.tex`/`.bib`/`.pdf` (LaTeX) o `.typ`/`.bib`/`.pdf` (Typst), con auditoría de rúbrica y verificación de citas en los tres motores. |
| `./tareas materia <carpeta> "<Nombre>"` | Crea una nueva materia dentro de `materias/` (workspace local ignorado por Git). |
| `./tareas tarea <materia> <código> "<Título>" [--grupal] [--formato TEMA]` | Inicializa una tarea con su estructura (`TAREA.md`, `enunciado/`, `capturas/`). |
| `./tareas rubrica <tarea> [--importar archivo]` | Visualiza o importa la rúbrica oficial en `TAREA.md` desde `.docx` o `.pdf`. |
| `./tareas esqueleto <tarea> [--palabras N]` | Genera secciones ponderadas por criterio en `generar_documento.py`. |
| `./tareas generar <tarea> [--desde-md] [--motor docx\|latex\|typst] [--verificar-citas] [--sin-pdf]` | Compila `generar_documento.py` o `documento.md` en el motor elegido, ejecuta auditoría de rúbrica (y opcionalmente verificación real de citas) y exporta a `.pdf`. |
| `./tareas comprobar <tarea> [--actualizar] [--verificar-citas]` | Audita el entregable (`.docx`, `.tex` o `.typ`) contra la rúbrica, frescura de artefactos y (opcionalmente) existencia real de DOIs/URLs/obras. |
| `./tareas verificar-citas <archivo.docx \| archivo.md \| tarea> [--estricto]` | Verifica en línea contra Crossref, OpenAlex, OpenLibrary y HTTP que todas las referencias existan y coincidan con lo citado. |
| `./tareas auditar [<materia>]` | Auditoría estática global de todas las tareas locales. |
| `./tareas pdf <archivo.docx \| carpeta>` | Convierte archivos `.docx` a `.pdf` mediante LibreOffice aislado. |
| `./tareas estado [<materia>]` | Muestra tabla de avance y cobertura de rúbrica. |
| `./tareas marcar <tarea> <estado>` | Actualiza el estado (`pendiente`, `lista`, `entregada`). |

### Comandos de Desarrollo y Calidad (`Makefile`)

| Comando | Descripción |
|---|---|
| `make setup` | Inicializa el entorno virtual (`.venv`), instala dependencias y prepara `.env`. |
| `make test` | Ejecuta la suite de pruebas unitarias e integración (`python -m unittest`). |
| `make lint` | Ejecuta análisis estático y de estilo con `ruff check plantillas tests examples`. |
| `make typecheck` | Verifica consistencia estática de tipos con `mypy plantillas`. |
| `make check-all` | Ejecuta `lint`, `typecheck`, `test` y `auditar` en secuencia. |
| `make clean` | Elimina cachés y artefactos temporales (`__pycache__`, `.mypy_cache`, `.ruff_cache`, `*.egg-info`). |

---

## Estructura del Proyecto

```text
document_generator/
├── plantillas/                     # Paquete Python principal (PEP 517/621)
│   ├── __init__.py                 # Fachada pública lazy PEP 562 (`from plantillas import ...`)
│   ├── tareas.py                   # Entrypoint CLI unificado
│   ├── cli/                        # Subcomandos CLI y servicio LibreOffice aislado
│   ├── nucleo/                     # plataforma, config, motor_base, bibliografia, fuentes_comunes, ir_documento
│   ├── wordml/                     # openxml_utils, omml, tablas_docx, bloques, apa_docx, formato_institucional, markdown_docx
│   ├── backends/                   # backend_latex (.tex/.bib/.pdf), backend_typst (.typ/.bib/.pdf) y futuros motores
│   ├── estilos/                    # temas (apa7, paper, theme.json), extractor_tema, preview_tema
│   ├── auditoria/                  # ficha, rubrica, esqueleto, comprobar, verificador_citas
│   ├── graficos/                   # visual (terminales 300 DPI y tarjetas académicas sobrias)
│   ├── materia/                    # Moldes de scaffolding de materias
│   └── tarea/                      # Moldes de scaffolding de tareas
├── examples/                       # Ejemplos completos reproducibles y verificados en CI
├── materias/                       # Workspace privado del usuario (solo .gitkeep en Git)
├── themes/                         # Temas compartidos y themes/local/ (ignorado por Git)
├── .agents/                     # Directrices y skills locales para agentes de IA
├── docs/                        # Documentación técnica modular (00- a 04-)
├── tests/                       # Suite de pruebas unitarias e integración
├── CHANGELOG.md / SECURITY.md   # Registro de cambios y política de seguridad
└── .githooks/                   # Hook pre-commit de prevención de fugas (.env / secretos)
```

---

## Documentación Técnica

La arquitectura interna, contratos del CLI, motores documentales y guías de infraestructura se mantienen en el catálogo modular Docs-as-Code:

- [Documentación Técnica Completa](docs/00-indice-general.md)
  - [01. Arquitectura y Modelo de Fichas](docs/01-arquitectura/01-vision-general-y-patrones.md)
  - [02. Motores Documentales, Temas y Componentes Visuales](docs/02-motores-documentales/00-arquitectura-motores-base.md)
  - [03. Especificación CLI y Auditoría Estática](docs/03-herramientas-y-cli/01-especificacion-cli-tareas.md)
  - [04. Empaquetado PEP 621, Multiplataforma, Seguridad y CI/CD](docs/04-infraestructura-y-portabilidad/01-empaquetado-pep621-y-entornos.md)
  - [05. Pruebas Unitarias, Cobertura y Pipeline CI/CD](docs/04-infraestructura-y-portabilidad/05-pruebas-y-ci-cd.md)

---

## Seguridad, Privacidad y Contribuciones

- `.env`, `materias/*`, `themes/local/*` y `themes/.previews/*` (conservando solo sus `.gitkeep`) están excluidos en `.gitignore` y protegidos por `.githooks/pre-commit`.
- La copia automática de PDFs a la carpeta Descargas del sistema está **desactivada por defecto** (`COPIAR_PDF_DESCARGAS=false`); actívala explícitamente en tu `.env` si la necesitas.
- Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para contribuir mejoras, nuevos presets o motores.

---

## Origen del Proyecto y Adaptaciones

Este repositorio parte de la base de [JosephBano/rubric-driven](https://github.com/JosephBano/rubric-driven), proyecto original de **Joseph Andrés Baño Naranjo** (licencia MIT), del cual hereda el paradigma *rubric-driven*, la estructura de materias/tareas, la importación de rúbricas, el flujo base del CLI `tareas` y el núcleo inicial de generación APA 7 y auditoría sobre `.docx`.

Sobre esa base, **Jorge Doicela** adaptó y amplió el proyecto a sus necesidades con las siguientes incorporaciones técnicas:

- **Arquitectura de motores y sistema de temas (`motor_base.py`, `temas.py`, `formato_institucional.py`, `extractor_tema.py`):** protocolo `BaseDocumentEngine`, presets oficiales `apa7` y `paper`, soporte para temas JSON (`themes/` y `themes/local/`), extracción automática de estilos desde archivos `.docx` y `.pdf` (`./tareas temas --extraer`), vistas previas (`preview_tema.py`) y portadas con autoría individual, grupal o corporativa.
- **Ingeniería OpenXML, ecuaciones OMML y componentes visuales (`omml.py`, `bloques.py`, `visual.py`, `fuentes_comunes.py`):** conversión LaTeX a Unicode y OMML vectorial compatible con Word y LibreOffice, bloques editoriales con parseo Markdown, índices automáticos (TOC), tablas con layout fijo (`APA 7` y `Grid`) y renderizadores de terminal/código a 300 DPI.
- **Refactorización modular y empaquetado PEP 621 (`plantillas/`, `plantillas/cli/`, `pyproject.toml`, `Makefile`):** migración de `_plantillas/` a paquete Python instalable (`pip install -e .`), separación del CLI en submódulos, subcomandos `auditar` y `temas`, y auditoría estática ampliada para detectar fugas de LaTeX/Markdown y defectos visuales.
- **Soporte multiplataforma, seguridad y ecosistema IA (`plataforma.py`, `setup.*`, `tareas.*`, `.githooks/`, `.agents/skills/`, `docs/`, `examples/`):** paridad Linux/macOS/Windows con CI en matriz Ubuntu/Windows, hook `pre-commit` contra fugas de secretos, exportación a Descargas opt-in, documentación técnica modular Docs-as-Code, skills especializadas para agentes IA y ampliación de la suite de pruebas (`tests/`).

---

## Licencia

El software base original es obra de **Joseph Andrés Baño Naranjo** y se distribuye bajo la licencia [MIT](LICENSE). Las adaptaciones, refactorizaciones y extensiones incorporadas en este repositorio por **Jorge Doicela** se distribuyen bajo los mismos términos de la licencia MIT, preservando intacto el aviso de derechos de autor y permisos original en [LICENSE](LICENSE).
