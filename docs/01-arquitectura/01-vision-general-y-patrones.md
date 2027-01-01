# Visión General y Patrones de Arquitectura

Este documento describe la arquitectura del sistema **document_generator**, el paradigma rector de desarrollo documental guiado por rúbricas (**rubric-driven**) y los patrones técnicos que gobiernan su ciclo de vida.

---

## 1. El Paradigma Rubric-Driven

En la educación superior técnica y en la ingeniería de software, los criterios de evaluación de un trabajo formal son definidos explícitamente por el cuerpo docente mediante rúbricas analíticas o matrices holísticas. Tradicionalmente, la redacción se realiza de forma libre y se intenta verificar la cobertura de los criterios de manera posterior, generando inconsistencias, desbalances de contenido y omisiones accidentales.

El enfoque **rubric-driven** invierte este flujo:

```
[Rúbrica Oficial (DOCX/PDF)]
            │
            ▼
[Ficha Estructurada TAREA.md]
            │
            ▼
[Esqueleto Ponderado por Pesos]
            │
            ▼
[Redacción de Secciones con Marcadores XML]
            │
            ▼
[Auditoría Estática Automática sobre el DOCX]
            │
       ┌────┴────┐
    [Falla]   [Aprobado]
       │         │
  (Corrección)   ▼
             [PDF Final Validado]
```

### Invariantes del Paradigma:
1. **Prioridad Absoluta de la Rúbrica:** Ninguna sección de desarrollo se redacta sin un identificador de criterio explícito (`C1`, `C2`, etc.) asociado a un peso porcentual o de puntaje.
2. **Ponderación Proporcional:** La extensión orientativa de palabras de cada sección es una función directa del peso porcentual de su criterio sobre el total del documento.
3. **Validación sobre el Artefacto Compilado:** La comprobación de cobertura no analiza el script generador (`generar_documento.py`) ni confía en declaraciones de texto; audita directamente la estructura OpenXML del archivo `.docx` resultante.

---

## 2. Pipeline de Procesamiento Documental

El ciclo de vida completo de un entregable académico se estructura en cinco etapas secuenciales:

```mermaid
flowchart TD
    A["1. Ingesta de Rúbrica\n(tareas rubrica --importar)"] --> B["2. Extracción y Normalización\n(TAREA.md | C1, C2...)"]
    B --> C["3. Generación de Esqueleto\n(tareas esqueleto)"]
    C --> D["4. Redacción Técnica y Citas\n(generar_documento.py)"]
    D --> E["5. Compilación WordML\n(python-docx)"]
    E --> F["6. Auditoría Estática XML\n(tareas comprobar)"]
    F -->|Criterios sin cubrir / Errores| D
    F -->|100% Cubierto sin Errores| G["7. Exportación a PDF\n(LibreOffice soffice)"]
    G --> H["8. Sincronización de Estado\n(tareas marcar lista)"]
```

### Descripción de Etapas:

1. **Ingesta de Rúbrica:** El comando `tareas rubrica <tarea> --importar <archivo.docx|pdf>` extrae tablas docentes nativas (incluyendo tablas PDF partidas entre páginas consecutivas), detecta cabeceras, identifica puntajes numéricos y asigna IDs canónicos (`C1`, `C2`, ...).
2. **Normalización:** La ficha `TAREA.md` consolida la rúbrica en formato tabular Markdown estándar con cuatro columnas canónicas: `ID`, `Criterio`, `Puntaje`, `Dónde se cumple`.
3. **Esqueleto Ponderado:** `tareas esqueleto` calcula la cuota teórica de palabras para cada sección en función de la longitud objetivo y genera llamadas estructuradas (`titulo(...)` o `titulo_seccion(...)`) con los parámetros de criterio correspondientes.
4. **Redacción Técnica:** Los integrantes del equipo o el agente desarrollan el contenido sustentado en fuentes validadas, ya sea en formato programático (`generar_documento.py`) o declarativo Markdown/YAML (`documento.md`), insertando citas automáticas, ecuaciones y tablas estructuradas.
5. **Compilación Multi-Backend:** El pipeline compila a paquete `.docx` (WordML vía `python-docx`), `.tex` + `.bib` (LaTeX vía `backend_latex.py`) o `.typ` + `.bib` (Typst vía `backend_typst.py`).
6. **Auditoría Estática:** `tareas comprobar` inspecciona el árbol XML del `.docx` (`w:document -> w:body`, estilos `w:pStyle`, marcadores `w:bookmarkStart`) o la Representación Intermedia `DocumentoIR` (en `latex`/`typst`), verificando cobertura de rúbrica, proporciones, citas y anomalías tipográficas.
7. **Exportación a PDF y Pre-Auditoría Visual:** Si y solo si la auditoría no arroja errores bloqueantes, se compila el PDF definitivo (LibreOffice headless aislado para `docx`, `xelatex`/`lualatex`/`pdflatex`/`tectonic` para `latex`, o `typst` para `typst`). En conversiones DOCX→PDF se ejecuta automáticamente `auditar_pdf_visual()` con `pymupdf` para detectar páginas en blanco, caracteres rotos (`U+FFFD`) y páginas con figuras.
8. **Sincronización:** Se actualiza la tabla de control en el `MATERIA.md` de la materia y el estado de la tarea pasa a `lista`.

---

## 3. Arquitectura de Módulos del Sistema

El software está desacoplado en componentes con responsabilidades bien delimitadas dentro del paquete `plantillas`:

| Módulo / Paquete | Responsabilidad | Interfaz Pública Principal |
|---|---|---|
| `tareas.py` | Despachador CLI ligero y registro de subcomandos. | `main()`, entrypoint `tareas` |
| `cli/comandos_gestion.py` | Controladores de ciclo de vida del repositorio. | `cmd_verificar()`, `cmd_materia()`, `cmd_tarea()`, `cmd_marcar()` |
| `cli/comandos_documentales.py` | Controladores del pipeline de generación, compilación Markdown, citas y rúbricas. | `cmd_rubrica()`, `cmd_esqueleto()`, `cmd_generar()`, `cmd_compilar()`, `cmd_comprobar()`, `cmd_verificar_citas()`, `cmd_auditar()` |
| `cli/comandos_temas.py` | Controladores de gestión de temas documentales, vistas previas y catálogo de estilos. | `cmd_temas()`, `cmd_estilos()` |
| `cli/servicio_pdf.py` | Aislamiento de procesos LibreOffice headless (perfil temporal por ejecución), conversión y pre-auditoría visual PDF. | `convertir_pdf()`, `auditar_pdf_visual()`, `ResultadoAuditoriaPdf`, `buscar_libreoffice()` |
| `cli/tablas.py` | Visualización tabular y estado agregado de tareas. | `cmd_estado()` |
| `nucleo/motor_base.py` | Protocolo base abstracto y catálogo de motores documentales. | `BaseDocumentEngine`, `registrar_motor()`, `obtener_motor()`, `marcar_elemento()` |
| `nucleo/bibliografia.py` / `nucleo/fuentes_comunes.py` | Gestor bibliográfico multi-estilo (APA 7, IEEE, Vancouver) y catálogo de fuentes pre-validadas. | `Bibliografia`, `ESTILOS_CITACION`, `cargar_en_bibliografia()` |
| `nucleo/ir_documento.py` | Representación Intermedia tipada (`DocumentoIR`) y parser Markdown/YAML único. | `parsear_markdown()`, `parsear_archivo_markdown()`, `extraer_frontmatter()` |
| `nucleo/config.py` / `nucleo/plataforma.py` | Resolución dinámica de workspace (`.env` / `DOCUMENT_GENERATOR_HOME`) y abstracción multiplataforma (LibreOffice, TinyTeX/LaTeX, Typst, procesos). | `cargar()`, `resolver_raiz()`, `buscar_libreoffice()`, `listar_compiladores_latex()`, `buscar_typst()` |
| `wordml/apa_docx.py` | Motor de maquetación bajo el estándar formal APA 7 (`MotorAPA7`). | `nuevo_documento()`, `titulo()`, `parrafo()`, `referencias()` |
| `wordml/formato_institucional.py` | Motor configurable por temas JSON (`MotorInstitucional`). | `nuevo_documento_tematico()`, `titulo_seccion()`, `marcar_transversal()` |
| `wordml/markdown_docx.py` | Backend declarativo IR hacia WordML (`.docx`). | `compilar_markdown()`, `compilar_ir_a_docx()` |
| `wordml/omml.py` / `wordml/bloques.py` / `wordml/openxml_utils.py` / `wordml/tablas_docx.py` | Ecuaciones OMML vectoriales, bloques editoriales, fichas de usuario, helpers OpenXML y tablas fijas APA/Grid sin `Pillow`. | `formula_bloque()`, `parrafo_estructurado()`, `enunciado_formal()`, `ficha_usuario()`, `tabla_estilizada()` |
| `backends/backend_latex.py` | Backend científico IR hacia LaTeX (`.tex` + `.bib` + fallback en cadena `xelatex`/`lualatex`/`pdflatex`/`tectonic`). | `renderizar_latex()`, `compilar_ir_a_latex()` |
| `backends/backend_typst.py` | Backend científico IR hacia Typst (`.typ` + `.bib` + compilación PDF instantánea). | `renderizar_typst()`, `compilar_ir_a_typst()` |
| `estilos/temas.py` / `estilos/extractor_tema.py` / `estilos/preview_tema.py` | Presets oficiales `apa7` y `paper`, carga JSON (`themes/` y `themes/local/`), extracción desde `.docx` y `.pdf` y catálogo visual. | `cargar_tema()`, `listar_temas()`, `extraer_tema()`, `extraer_tema_desde_docx()`, `extraer_tema_desde_pdf()`, `generar_preview_tema()` |
| `graficos/visual.py` | Renderizado gráfico 300 DPI (terminales CLI, tarjetas académicas sobrias, flechas y flujos horizontales). | `renderizar_terminal()`, `dibujar_tarjeta_academica()`, `dibujar_flecha()`, `renderizar_flujo_horizontal()` |
| `auditoria/rubrica.py` / `auditoria/esqueleto.py` / `auditoria/ficha.py` | Extracción de rúbricas (`.docx` y `.pdf`), esqueletos ponderados y parseo bidireccional de `TAREA.md`/`MATERIA.md`. | `leer()`, `importar()`, `importar_docx()`, `importar_pdf()`, `aplicar()`, `leer_tarea()`, `normalizar_autoria()` |
| `auditoria/comprobar.py` | Auditoría estática sobre WordML y sobre `DocumentoIR` (agnóstica del motor) + auditoría global. | `analizar()`, `comprobar()`, `comprobar_ir()`, `buscar_artefacto()`, `auditar_todo()` |
| `auditoria/verificador_citas.py` | Verificación real en línea de DOIs (Crossref), URLs (HTTP) y metadatos (OpenAlex/OpenLibrary). | `verificar_docx()`, `verificar_ir()`, `verificar_markdown()`, `imprimir_informe()` |

---

## 4. Patrón de Detección de Criterios (Invisible Bookmarks)

Para vincular una sección del documento con un criterio de la rúbrica sin alterar la estética visual ni requerir texto artificial visible para el docente, el sistema utiliza el estándar de marcadores nativos de OpenXML (`w:bookmarkStart` y `w:bookmarkEnd`):

```xml
<w:p>
  <w:pPr>
    <w:pStyle w:val="Heading1"/>
  </w:pPr>
  <!-- Marcador de auditoría estática invisible en la impresión -->
  <w:bookmarkStart w:id="1" w:name="rubrica_C1"/>
  <w:r>
    <w:t>1. Marco Teórico de la Lógica Proposicional</w:t>
  </w:r>
  <w:bookmarkEnd w:id="1"/>
</w:p>
```

Para criterios transversales (como redacción, ortografía, formato o trabajo grupal que aplican a la totalidad del informe), se inyecta el sufijo `_todo` (`rubrica_C5_todo`). El motor de auditoría reconoce este marcador en cualquier sección del cuerpo e indexa el criterio como satisfecho en todo el documento.

---

## 5. Fachada Pública Lazy PEP 562 (`plantillas/__init__.py`)

Para mantener compatibilidad con importaciones cortas (`from plantillas import apa_docx, bloques, omml, temas`) tras la reorganización modular por dominios (`nucleo/`, `wordml/`, `backends/`, `estilos/`, `auditoria/`, `graficos/`, `cli/`), `plantillas/__init__.py` implementa `__getattr__` (PEP 562):

* **Carga perezosa real:** los 24 submódulos listados en `__all__` se importan únicamente al ser accedidos, evitando cargar `Pillow`, `python-docx` o `pymupdf` durante comandos ligeros como `tareas verificar`.
* **Versión unificada:** expone `plantillas.__version__` resuelta dinámicamente desde los metadatos del paquete instalado (`importlib.metadata.version("document-generator")`, fallback `"1.0.0"`).
* **Soporte de tipado estático:** un bloque `if TYPE_CHECKING:` declara las importaciones explícitas para que `mypy` y los IDEs resuelvan todos los símbolos sin perder la carga diferida en tiempo de ejecución.

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
