# Backends Científicos (`ir_documento`, `backend_latex`, `backend_typst`)

Este documento especifica la arquitectura del compilador declarativo en dos fases que desacopla el documento fuente Markdown/YAML de los formatos de salida de publicación científica (**LaTeX** y **Typst**), compartiendo el mismo análisis de rúbricas y citación que el backend WordML.

---

## 1. Arquitectura en Dos Fases (`DocumentoIR`)

El módulo [ir_documento.py](../../plantillas/nucleo/ir_documento.py) actúa como frontera intermedia tipada entre el parser Markdown/YAML y los tres motores de salida:

```mermaid
flowchart LR
    MD["documento.md\n(Frontmatter YAML + Cuerpo)"] --> IR["plantillas/nucleo/ir_documento.py\nDocumentoIR + generar_bibtex()"]
    IR --> DOCX["wordml/markdown_docx.py\n(.docx + LibreOffice PDF)"]
    IR --> TEX["backends/backend_latex.py\n(.tex + _referencias.bib + PDF)"]
    IR --> TYP["backends/backend_typst.py\n(.typ + _referencias.bib + PDF)"]
    IR --> AUD["auditoria/comprobar.py\ncomprobar_ir()"]
    IR --> CIT["auditoria/verificador_citas.py\nverificar_ir()"]
```

### Modelo de Datos de `DocumentoIR`

| Clase (`dataclass`) | Campos Principales | Rol en el Árbol IR |
|---|---|---|
| `DocumentoIR` | `meta`, `bloques`, `referencias`, `transversales`, `criterios_referencias`, `ruta_origen` | Contenedor raíz; expone `titulo()` y `construir_bibliografia(estilo)`. |
| `ReferenciaIR` | `clave`, `autores`, `anio`, `titulo`, `fuente`, `url`, `detalles`, `tipo`, `texto` | Entrada bibliográfica estructurada exportable a `Bibliografia` o BibTeX. |
| `EncabezadoIR` | `nivel`, `texto`, `criterios` | Encabezado de sección con IDs de rúbrica (`{#C1}`, `{criterios="C1, C2"}`). |
| `ParrafoIR` | `texto` | Párrafo con sintaxis inline (`**`, `*`, `` ` ``, `[@clave]`, `@clave`). |
| `CitaBloqueIR` | `etiqueta`, `texto` | Consigna o cita en bloque derivada de `> ...`. |
| `CodigoIR` | `codigo`, `lenguaje` | Bloque de código cercado (` ```lang `). |
| `EcuacionIR` | `expresion`, `leyenda` | Ecuación en bloque `$$ ... $$` con leyenda opcional. |
| `TablaIR` | `encabezados`, `filas` | Tabla Markdown normalizada con `dividir_fila_tabla()`. |
| `FiguraIR` | `ruta`, `alt`, `pie`, `numero` | Imagen referenciada con pie de figura. |
| `ListaItemIR` | `texto`, `ordenado`, `marcador` | Elemento de lista con viñeta o numerada. |
| `SaltoPaginaIR` | *(marcador vacío)* | Salto de página explícito (`---` o `<!-- pagebreak -->`). |

### Funciones Clave de `ir_documento.py`

* `parsear_yaml_simple(texto)`: parser YAML ligero sin dependencias externas (si `PyYAML` está instalado en el entorno, delega a `yaml.safe_load`).
* `extraer_frontmatter(texto)` / `extraer_atributos_encabezado(texto)`: separa cabecera YAML y extrae atributos de rúbrica (`{#C1}`, `{criterios="..."}`).
* `parsear_markdown(texto, *, ruta_origen=None)` / `parsear_archivo_markdown(ruta_md)` / `normalizar_lista_str(valor)`: producen una instancia completa de `DocumentoIR` normalizando listas de autores, palabras clave y transversales.
* `generar_bibtex(referencias)`: serializa la lista de `ReferenciaIR` a un archivo BibTeX (`.bib`) estándar (`@book`, `@article`, `@incollection`, `@techreport`) con claves sanitizadas, compartido por LaTeX y Typst.

---

## 2. Backend LaTeX (`plantillas/backends/backend_latex.py`)

Genera documentos `.tex` y `_referencias.bib` listos para compilar localmente o importar directamente en Overleaf / arXiv.

### Presets Soportados

| Preset (`tema`) | Maquetación | Uso Principal |
|---|---|---|
| `paper` (`arxiv`, `preprint`) | 1 columna moderna (`XCharter` / estilo preprint), resumen en página 1, enlaces y correspondencia al pie. | Preprints científicos, arXiv e informes técnicos extensos. |
| `ieee` | 2 columnas (`IEEEtran` / formato conferencia), citación numérica `[N]`. | Artículos de conferencia o journal IEEE. |
| `apa7` | 1 columna estilo APA 7, doble espacio, márgenes de 1" y referencias con sangría francesa. | Trabajos universitarios, tesis y manuscritos APA 7 en LaTeX. |

### Contratos y Garantías Técnicas

* **Preservación Matemática Nativa:** el contenido dentro de bloques `$$ ... $$` se emite sin degradación en LaTeX nativo (soportando entornos `align`, matrices, integrales y teoremas).
* **Escape Seguro (`escapar_latex`):** escapa en un solo pase `\`, `&`, `%`, `$`, `#`, `_`, `{`, `}`, `~` y `^` en prosa, evitando doble escape y manteniendo intactos macros inline (`\texttt`, `\textbf`, `\textit`, `\cite`).
* **Autoría Unificada:** resuelve `modalidad`, `grupo`, `integrantes`, `docente` e `institucion` a través de `ficha.resolver_metadatos_ir()` con la misma precedencia que WordML (`YAML > TAREA.md > .env`).
* **Compilación PDF en Cadena (`compilar_pdf_latex`):** consulta `plataforma.listar_compiladores_latex()` en orden `LATEX_BIN` → `xelatex` → `lualatex` → `pdflatex` → `tectonic`. Si el primer compilador falla (por ejemplo, `tectonic` sin acceso a red), intenta el siguiente disponible. Admite `TECTONIC_BUNDLE_URL` para repositorios de paquetes alternativos.
* **Retorno Estructurado (`ResultadoLatex`):** `ruta_tex`, `ruta_bib`, `ruta_pdf`, `compilador_usado`, `error_compilacion`.

```python
from plantillas.backends import backend_latex
from plantillas.nucleo import ir_documento

doc_ir = ir_documento.parsear_archivo_markdown("documento.md")
res = backend_latex.compilar_ir_a_latex(
    doc_ir,
    salida="salida/articulo.tex",
    tema="paper",
    estilo_citas="ieee",
    compilar_pdf=True,
)
```

---

## 3. Backend Typst (`plantillas/backends/backend_typst.py`)

Genera documentos `.typ` + `_referencias.bib` con microtipografía científica y compilación a PDF en milisegundos.

### Presets Soportados

| Preset (`tema`) | Maquetación | Compilación PDF |
|---|---|---|
| `paper` (`arxiv`, `preprint`) | 1 columna moderna con cabecera en página 1, resumen, enlaces y correspondencia. | Paquete Python `typst` (`pip install -e ".[typst]"`) o binario `typst` en `PATH`. |
| `ieee` | 2 columnas con numeración de secciones y citas numéricas `[N]`. | Mismo compilador Typst. |
| `apa7` | 1 columna, márgenes de 1", doble espacio y referencias APA 7. | Mismo compilador Typst. |

### Contratos y Garantías Técnicas

* **Escape Seguro (`escapar_typst`):** escapa en un solo pase comentarios (`//`, `/*`) y caracteres de marcado (`\`, `#`, `$`, `*`, `_`, `<`, `>`, `@`, `` ` ``, `[`, `]`, `~`).
* **Traducción Matemática (`_latex_math_a_typst`):** convierte expresiones LaTeX comunes (`\frac{a}{b}`, `\sqrt{x}`, `\text{...}`, `\operatorname{...}`, entornos `align`/`equation` y símbolos Unicode vía `omml.normalizar_latex_a_unicode()`) a sintaxis matemática válida de Typst.
* **Compilación PDF (`compilar_pdf_typst`) y Retorno Estructurado (`ResultadoTypst`):** ejecuta el paquete Python `typst` o el binario `typst` del `PATH` y devuelve `ruta_typ`, `ruta_bib`, `ruta_pdf`, `motor_usado` y `error_compilacion`.

```python
from plantillas.backends import backend_typst
from plantillas.nucleo import ir_documento

doc_ir = ir_documento.parsear_archivo_markdown("documento.md")
res = backend_typst.compilar_ir_a_typst(
    doc_ir,
    salida="salida/articulo.typ",
    tema="ieee",
    estilo_citas="ieee",
    compilar_pdf=True,
)
```

---

## 4. Invocación desde CLI y Política de Fallbacks

```bash
# Compilación directa
./tareas compilar documento.md --motor latex --tema paper
./tareas compilar documento.md --motor typst --tema ieee --citas ieee

# Compilación dentro de una tarea con auditoría de rúbrica (comprobar_ir) y verificación de citas
./tareas generar materias/<materia>/<tarea> --desde-md --motor typst --verificar-citas
```

Si el compilador PDF (`xelatex`/`tectonic` o `typst`) no está instalado en el equipo, ambos backends exportan los archivos fuente (`.tex`/`.typ` + `_referencias.bib`), ejecutan la auditoría de rúbrica (`comprobar_ir()`) y emiten un `[aviso]` con la instrucción de instalación correspondiente devolviendo código de salida `0`. Si el compilador sí está instalado pero falla la compilación por error sintáctico o de activos, se reporta `[error]` en `stderr` con código de salida `1`.

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
