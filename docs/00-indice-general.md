# Documentación Técnica — document_generator (rubric-driven)

Bienvenido a la documentación técnica modular de **document_generator**. Este repositorio implementa un sistema integral de ingeniería documental asistido por rúbricas (**rubric-driven architecture**), diseñado para la preparación, estructuración ponderada, generación estandarizada y verificación estática de documentos bajo norma **APA 7** y temas configurables mediante `theme.json`.

---

## 1. Estructura de la Documentación

La documentación se organiza bajo una taxonomía jerárquica numérica de dos dígitos (`01-`, `02-`, ...), garantizando modularidad, navegación predecible y compatibilidad con generadores de sitios estáticos:

```
docs/
├── 00-indice-general.md                              # Índice maestro y mapa de navegación
├── 01-arquitectura/
│   ├── 01-vision-general-y-patrones.md               # Paradigma rubric-driven, pipeline y componentes
│   └── 02-modelo-de-datos-y-fichas.md                # Esquema de TAREA.md, MATERIA.md y parseo de rúbricas
├── 02-motores-documentales/
│   ├── 00-arquitectura-motores-base.md               # Protocolo BaseDocumentEngine, marcadores XML y catálogo
│   ├── 01-motor-apa7.md                              # Generador APA 7, citas, bibliografía y marcadores
│   ├── 02-motor-institucional-y-temas.md             # Motor multi-propósito, presets/JSON, extractor .docx/.pdf y OMML
│   ├── 03-componentes-visuales-y-tablas.md           # Terminales 300 DPI, tarjetas académicas, código WordML y tablas APA/Grid
│   ├── 04-entrada-declarativa-citas-y-preview.md     # Compilador Markdown/YAML, citas APA 7/IEEE/Vancouver y preview de temas
│   └── 05-backends-cientificos-latex-typst.md        # Representación Intermedia (DocumentoIR), BibTeX y backends LaTeX/Typst
├── 03-herramientas-y-cli/
│   ├── 01-especificacion-cli-tareas.md               # Contrato y especificación del CLI tareas
│   └── 02-auditoria-estatica-comprobar.md            # Motor de auditoría estática XML, tipografía y comprobación
├── 04-infraestructura-y-portabilidad/
│   ├── 01-empaquetado-pep621-y-entornos.md           # pyproject.toml, virtualenv y bootstrapping de pip
│   ├── 02-soporte-multiplataforma.md                 # Paridad Linux, macOS y Windows (setup, wrappers, Makefile)
│   ├── 03-seguridad-y-githooks.md                    # Hook pre-commit, variables de entorno y privacidad
│   ├── 04-agentes-harnesses-y-api-keys.md            # Uso local sin IA, suscripciones y harnesses BYOK (API key)
│   └── 05-pruebas-y-ci-cd.md                         # Suite de pruebas (tests/), cobertura y matriz GitHub Actions
```

---

## 2. Mapa Rápido de Referencia

| Módulo | Descripción Técnica | Archivos Fuente Relacionados |
|---|---|---|
| [01. Arquitectura General](01-arquitectura/01-vision-general-y-patrones.md) | Principios de diseño *rubric-driven*, flujo de datos y modelo conceptual. | `plantillas/tareas.py`, `plantillas/cli/`, `plantillas/nucleo/motor_base.py` |
| [02. Modelo de Fichas](01-arquitectura/02-modelo-de-datos-y-fichas.md) | Especificación de esquemas Markdown para metadatos de tareas y materias. | `plantillas/auditoria/ficha.py`, `plantillas/auditoria/rubrica.py` |
| [03. Arquitectura de Motores](02-motores-documentales/00-arquitectura-motores-base.md) | Protocolo abstracto BaseDocumentEngine, marcadores XML y catálogo. | `plantillas/nucleo/motor_base.py` |
| [04. Motor APA 7](02-motores-documentales/01-motor-apa7.md) | Maquetación bajo el estándar APA 7 (estudiante), citación y bibliografía. | `plantillas/wordml/apa_docx.py`, `plantillas/nucleo/bibliografia.py`, `plantillas/nucleo/motor_base.py`, `plantillas/nucleo/fuentes_comunes.py` |
| [05. Motor Institucional y Temas](02-motores-documentales/02-motor-institucional-y-temas.md) | Presets oficiales `apa7` y `paper`, temas configurables por `theme.json`, extractor de `.docx`/`.pdf`, OMML y bloques editoriales. | `plantillas/estilos/temas.py`, `plantillas/estilos/extractor_tema.py`, `plantillas/wordml/formato_institucional.py`, `plantillas/wordml/omml.py`, `plantillas/wordml/bloques.py` |
| [06. Componentes Visuales y Tablas](02-motores-documentales/03-componentes-visuales-y-tablas.md) | Terminales 300 DPI, tarjetas académicas sin barra lateral, código WordML y tablas (APA 7 / Grid). | `plantillas/graficos/visual.py`, `plantillas/wordml/tablas_docx.py`, `plantillas/wordml/apa_docx.py`, `plantillas/wordml/bloques.py` |
| [07. Entrada Declarativa, Citas y Preview](02-motores-documentales/04-entrada-declarativa-citas-y-preview.md) | Compilador declarativo Markdown/YAML, citación APA 7/IEEE/Vancouver, preview de temas y catálogo visual. | `plantillas/wordml/markdown_docx.py`, `plantillas/nucleo/bibliografia.py`, `plantillas/estilos/preview_tema.py` |
| [08. Backends Científicos LaTeX y Typst](02-motores-documentales/05-backends-cientificos-latex-typst.md) | Representación Intermedia tipada (`DocumentoIR`), generación BibTeX y compilación a `.tex`/`.typ` y PDF. | `plantillas/nucleo/ir_documento.py`, `plantillas/backends/backend_latex.py`, `plantillas/backends/backend_typst.py` |
| [09. Especificación CLI](03-herramientas-y-cli/01-especificacion-cli-tareas.md) | Comandos del despachador `tareas` (subcomandos, flags, códigos de salida y variables de entorno). | `plantillas/tareas.py`, `plantillas/cli/`, `plantillas/nucleo/config.py`, `tareas`, `tareas.bat`, `tareas.ps1` |
| [10. Auditoría Estática](03-herramientas-y-cli/02-auditoria-estatica-comprobar.md) | Motor de verificación WordML e IR, estética editorial, proporciones, auditoría global y verificación real de citas. | `plantillas/auditoria/comprobar.py`, `plantillas/auditoria/verificador_citas.py`, `plantillas/cli/comandos_documentales.py` |
| [11. Empaquetado PEP 621](04-infraestructura-y-portabilidad/01-empaquetado-pep621-y-entornos.md) | Instalación estándar editable, dependencias, calidad y entorno IDE. | `pyproject.toml`, `requirements.txt`, `.vscode/settings.json`, `Makefile` |
| [12. Multiplataforma](04-infraestructura-y-portabilidad/02-soporte-multiplataforma.md) | Scripts de aprovisionamiento en Linux, macOS y Windows, wrappers y abstracción del SO. | `setup.sh`, `setup.bat`, `setup.ps1`, `plantillas/nucleo/plataforma.py`, `plantillas/cli/servicio_pdf.py` |
| [13. Seguridad y Hooks](04-infraestructura-y-portabilidad/03-seguridad-y-githooks.md) | Controles preventivos contra fugas de `.env`, `materias/` y credenciales. | `.githooks/pre-commit`, `.env.example`, `.gitignore`, `SECURITY.md` |
| [14. Agentes, Harnesses y API Keys](04-infraestructura-y-portabilidad/04-agentes-harnesses-y-api-keys.md) | Modos de operación (local sin IA, suscripción y pago por token BYOK en OpenCode, Claude Code, Cline, Gemini CLI). | `.agents/AGENTS.md`, `.agents/skills/` |
| [15. Pruebas y CI/CD](04-infraestructura-y-portabilidad/05-pruebas-y-ci-cd.md) | Arquitectura de pruebas (`tests/`), ejemplos reproducibles, cobertura y pipeline de integración continua. | `tests/`, `examples/`, `.github/workflows/tests.yml`, `Makefile`, `CONTRIBUTING.md` |

---

## 3. Procedencia y Licencia

Este proyecto deriva de [JosephBano/rubric-driven](https://github.com/JosephBano/rubric-driven) (autor original: **Joseph Andrés Baño Naranjo**) y ha sido adaptado y extendido por **Jorge Doicela** bajo los mismos términos de la licencia MIT, manteniendo intacto el aviso de derechos de autor original en [LICENSE](../LICENSE).

- [Volver al README](../README.md)
