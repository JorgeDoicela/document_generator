# Entrada Declarativa Markdown/YAML, Citación Multi-Estilo y Vista Previa de Temas

Este documento especifica tres capacidades desacopladas del framework documental: la compilación declarativa desde Markdown con frontmatter YAML (`plantillas/wordml/markdown_docx.py`), el soporte de citación en múltiples estándares (`APA 7`, `IEEE` y `Vancouver`) y la generación automatizada de vistas previas visuales de temas (`plantillas/estilos/preview_tema.py`).

---

## 1. Compilador Declarativo Multi-Backend (`ir_documento.py`, `markdown_docx.py`, `backend_latex.py`, `backend_typst.py`)

El compilador opera en dos fases: `plantillas/nucleo/ir_documento.py` parsea el archivo Markdown + frontmatter YAML hacia una Representación Intermedia tipada (`DocumentoIR`), y el backend elegido (`--motor docx|latex|typst`) genera la salida final:

- **`docx` (defecto, `markdown_docx.py`):** genera `.docx` + `.pdf` (LibreOffice) con marcadores XML de rúbrica, ecuaciones OMML y auditoría estática.
- **`latex` (`backend_latex.py`):** genera `.tex` + `_referencias.bib` con presets `paper` (1 columna estilo Google Research `XCharter`), `ieee` (2 columnas) y `apa7`, preservando el 100% del LaTeX matemático nativo (`align`, matrices, integrales) y compilando opcionalmente con `tectonic`/`xelatex`/`pdflatex`.
- **`typst` (`backend_typst.py`):** genera `.typ` + `_referencias.bib` con presets `paper`, `ieee` (2 columnas) y `apa7`, y compila a PDF en milisegundos mediante `pip install -e ".[typst]"`.

El parser YAML integrado opera sin dependencias externas obligatorias (delega a `PyYAML` únicamente si está instalado en el entorno).

### 1.1 Esquema del Frontmatter YAML

```yaml
---
titulo: "Título del Documento"
subtitulo: "Subtítulo o Materia"
motor: docx                    # docx (defecto) | latex | typst
tema: apa7                     # apa7 | paper (arxiv/preprint) | ieee | nombre_tema_json | ruta/theme.json
estilo_citas: apa7             # apa7 | ieee | vancouver
modalidad: individual          # individual | grupal
autor: "Ana Pérez"             # o lista en integrantes: ["Ana Pérez", "Luis Gómez"]
grupo: "Grupo 1"               # opcional en modalidad grupal
institucion: "Institución"
carrera: "Carrera / Área"
docente: "Docente / Revisor"
fecha: "2026"
indice: false
resumen: "Resumen ejecutivo del documento."
palabras_clave: [Markdown, YAML, OMML]
enlaces: ["GitHub: github.com/ejemplo/repo", "Web: ejemplo.org"]  # opcional (modo paper/latex/typst)
contacto: "autor@institucion.edu"                                  # opcional (pie pág. 1 en modo paper/latex/typst)
transversales: [C4]            # criterios de rúbrica aplicados a todo el documento
criterios_referencias: [C3]    # opcional; también se puede marcar con # Referencias {#C3}
salida: "informe_final.docx"   # opcional; `compilar` usa el nombre del .md, `generar --desde-md` aplica <CODIGO>_<Titulo>_<SUFIJO|Grupo>.<ext>
referencias:
  - clave: russell2021
    autores: ["Russell, S.", "Norvig, P."]
    anio: 2021
    titulo: "Artificial Intelligence: A Modern Approach"
    fuente: "Pearson"
    detalles: "4.a ed."
    tipo: libro                # libro | articulo | capitulo | informe
    url: ""
---
```

### 1.2 Sintaxis Soportada en el Cuerpo Markdown

| Elemento Markdown | Resultado OpenXML | Módulo Invocado |
|---|---|---|
| `# Título {#C1}` / `## Sub {criterios="C1, C2"}` | Encabezado `Heading 1..3` con marcador invisible `rubrica_C*` | `apa_docx.titulo()` |
| `[@clave]` / `[@clave, p. 15]` / `[@c1; @c2]` | Cita parentética o numérica según `estilo_citas` | `Bibliografia.cita()` |
| `@clave` / `[@!clave]` | Cita narrativa (ignora correos y bloques de código inline) | `Bibliografia.cita_narrativa()` |
| `$$ \forall x \in \mathcal{S} $$ {leyenda="Ec. 1."}` | Ecuación vectorial `<m:oMathPara>` sin fugas LaTeX | `omml.formula_bloque()` |
| ```` ```python ... ``` ```` | Bloque de código monoespaciado estilizado | `bloques.codigo_bloque()` |
| `\| Col 1 \| Col 2 \|` | Tabla con `w:tblLayout="fixed"` en modo `apa` o `grid` | `bloques.tabla_academica()` |
| `> **Consigna:** Texto` | Enunciado formal sin cajas coloreadas ni barras laterales | `bloques.enunciado_formal()` |
| `` ![Descripción](ruta.png) `` | Figura numerada con pie idempotente | `bloques.caja_captura_evidencia()` |
| `- Elemento` / `1. Elemento` | Lista con viñetas o numerada sin estiramiento tipográfico | `apa_docx.vinieta()` / `parrafo()` |
| `---` o `<!-- pagebreak -->` | Salto de página explícito | `apa_docx.salto_de_pagina()` |

### 1.3 Uso desde CLI

```bash
# Compilar cualquier archivo Markdown/YAML independiente
./tareas compilar examples/ejemplo_markdown/documento.md
./tareas compilar documento.md --tema paper --citas ieee --sin-pdf
./tareas compilar documento.md --motor latex --tema paper
./tareas compilar documento.md --motor typst --tema ieee --citas ieee

# Compilar documento.md dentro de una tarea con auditoría de TAREA.md
# Hereda modalidad, grupo, integrantes y docente desde TAREA.md/.env en los tres motores
# y genera <CODIGO>_<Titulo>_<SUFIJO|Grupo>.(docx|tex|typ) salvo que YAML declare `salida:`
./tareas generar materias/<materia>/<tarea> --desde-md [--motor docx|latex|typst]
```

---

## 2. Formatos de Citación (`APA 7`, `IEEE` y `Vancouver`)

La clase `Bibliografia` en [bibliografia.py](../../plantillas/nucleo/bibliografia.py) (re-exportada en [apa_docx.py](../../plantillas/wordml/apa_docx.py)) soporta tres estilos configurables mediante `Bibliografia(estilo="apa7" | "ieee" | "vancouver")`:

| Estilo | Cita en Texto | Cita Múltiple | Cita Narrativa | Orden en Referencias | Formato de Entrada |
|---|---|---|---|---|---|
| `apa7` | `(Ramos, 2024)` | `(Lee, 2023; Ramos, 2024)` | `Ramos (2024)` | Alfabético por apellido | `Ramos, J. (2024). *Título*. Fuente.` |
| `ieee` | `[1]` | `[1], [2]` | `Ramos [1]` | Orden de aparición | `[1] J. Ramos, *Título*. Fuente, 2024.` |
| `vancouver` | `(1)` | `(1,2)` | `Ramos (1)` | Orden de aparición | `1. Ramos J. Título. Fuente. 2024.` |

### Auditoría Estática Biyectiva (`comprobar.py`)

El motor [comprobar.py](../../plantillas/auditoria/comprobar.py) detecta automáticamente el estilo de la sección `Referencias` inspeccionando sus entradas compiladas en el `.docx`:

1. **Modo IEEE (`[N] ...`):** extrae citas `[N]` del cuerpo y verifica correspondencia biyectiva con los índices `[N]` en `Referencias`.
2. **Modo Vancouver (`N. ...`):** extrae citas `(N)`, `(N,M)` y rangos `(N-M)` del cuerpo y verifica correspondencia biyectiva con `N.` en `Referencias`.
3. **Modo APA 7 (defecto):** verifica correspondencia autor-año entre citas narrativas/parentéticas y entradas alfabéticas.

---

## 3. Vista Previa Automática de Temas (`plantillas/estilos/preview_tema.py`)

El módulo [preview_tema.py](../../plantillas/estilos/preview_tema.py) expone `generar_preview_tema()` y `generar_previews()` (exportados a PDF mediante `exportar_preview_pdf()` en `cli/comandos_temas.py`) para validar temas personalizados (`themes/` y `themes/local/`) en portada, tipografía, tablas, OMML y código. Al exportar a PDF, el archivo `.docx` temporal se elimina automáticamente para conservar únicamente los `.pdf` limpios en `themes/.previews/`.

```bash
# Generar vista previa (.pdf) de un tema personalizado específico
./tareas temas --preview mi-tema

# Generar muestras para todos los temas personalizados (omite apa7 para no duplicar el catálogo)
./tareas temas --preview todos
```

La carpeta de salida por defecto (`themes/.previews/`) está excluida en `.gitignore` para evitar versionar artefactos temporales.

---

## 4. Catálogo Comparativo de Todos los Estilos (`tareas estilos`)

Para consultar todas las opciones disponibles por componente (`obtener_catalogo_estilos()`) y generar el muestrario visual completo en `.pdf` (`generar_catalogo_estilos()`), cubriendo tablas `apa` vs. `grid`, terminales/código `light`/`dark`/`minimalista`, citación `apa7`/`ieee`/`vancouver`, bloques OMML/enunciados, temas documentales y portadas `individual` vs. `grupal`:

```bash
# Ver el catálogo completo en consola con dónde se configura cada opción
./tareas estilos

# Generar muestrario visual comparativo en themes/.previews/catalogo_estilos.pdf
./tareas estilos --catalogo
```

Para el detalle completo de la Representación Intermedia (`DocumentoIR`), generación BibTeX y compilación científica, consulta [05. Backends Científicos LaTeX y Typst](05-backends-cientificos-latex-typst.md).

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
