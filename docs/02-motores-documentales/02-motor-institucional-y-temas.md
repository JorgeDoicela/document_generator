# Motor Documental Institucional y Sistema de Temas (`formato_institucional`, `temas`, `extractor_tema`)

Los módulos `plantillas.formato_institucional`, `plantillas.temas`, `plantillas.extractor_tema`, `plantillas.omml` y `plantillas.bloques` conforman un motor documental multi-propósito totalmente desacoplado de marcas o universidades específicas.

Permite generar documentos bajo los presets oficiales **APA 7 (`apa7`)** y **Preprint Científico (`paper`, alias `arxiv`/`preprint`)**, o con la identidad visual de cualquier institución mediante archivos **`theme.json`** configurables.

---

## 1. Catálogo de Presets y Temas JSON (`plantillas.temas`)

El sistema incluye dos presets oficiales integrados (`apa7` y `paper`) y carga dinámicamente temas personalizados desde `themes/<nombre>/theme.json` o `themes/local/<nombre>/theme.json` (ignorado por Git para marcas privadas):

| Preset / Modo | Tipografía | Papel / Interlineado | Estilo de Portada y Tabla | Caso de Uso |
|---|---|---|---|---|
| `apa7` | Times New Roman 12 pt | US Letter / `2.0` | Portada formal aparte / `apa` (3 líneas) | Estándar oficial APA 7.ª edición (márgenes 1", niveles H1–H5). |
| `paper` (`arxiv`, `preprint`) | Georgia 11 pt | A4 (`8.27" × 11.69"`) / `1.24` | Cabecera directa en pág. 1 (`articulo`) / `apa` (booktabs) | Artículos científicos, preprints técnicos e informes de investigación a 1 columna. |
| `theme.json` | Configurable | Configurable | `portada` o `articulo` / `apa` o `grid` | Plantillas institucionales o personalizadas en `themes/` o `themes/local/`. |

### Esquema de `theme.json`

Un tema personalizado se crea manualmente (`./tareas temas --crear mi-tema --base apa7|paper --local`) o se extrae automáticamente desde cualquier plantilla `.docx` o `.pdf` existente (`./tareas temas --extraer plantilla.pdf --nombre mi-tema`):

| Clave JSON | Tipo | Uso |
|---|---|---|
| `hereda` | `str` | Preset base (`apa7` o `paper`). |
| `fuente`, `tamano_cuerpo`, `tamano_h1..h3` | `str` / `float` | Jerarquía tipográfica de cuerpo y encabezados. |
| `ancho_pagina`, `alto_pagina` | `float` | Dimensiones de página en pulgadas (`8.5 × 11.0` US Letter o `8.27 × 11.69` A4). |
| `estilo_portada` | `"portada"` \| `"articulo"` | Página de portada separada (`portada`) o cabecera directa en página 1 con resumen (`articulo`). |
| `interlineado`, `espacio_despues`, `margen_*` | `float` | Geometría de página (márgenes en pulgadas) y espaciado. |
| `color_primario`, `color_texto`, `color_secundario` | Hex (`#1B365D`) o RGB | Paleta cromática de títulos, portada y pies. |
| `estilo_tabla` | `"apa"` \| `"grid"` | Estilo de tablas por defecto del tema. |
| `logo_portada`, `imagen_encabezado`, `banner_inferior` | Ruta relativa opcional | Activos gráficos locales (escudo, membrete y banner inferior). |
| `encabezado_texto`, `pie_texto` | `str` | Textos opcionales de encabezado y pie de página. |

---

## 2. Portada Formal y Autoría Desacoplada (`aplicar_portada`)

`formato_institucional.aplicar_portada()` (invocada automáticamente por `nuevo_documento_tematico()` y por `apa_docx.nuevo_documento(..., formato=...)`) soporta autoría individual, grupal y corporativa:

1. **Modalidad Individual vs. Grupal:**
   - **Individual:** imprime `ESTUDIANTE:` (en `apa7` o tareas con `TAREA.md`) o `AUTOR:` (en temas JSON independientes), tomando estrictamente el primer integrante (`lista[:1]`).
   - **Grupal:** imprime `{(grupo or 'GRUPO DE TRABAJO').upper()} — INTEGRANTES:` seguido de la lista completa de integrantes.
2. **Resolución Jerárquica de Integrantes:**
   - Parámetro explícito `integrantes` → metadatos de `TAREA.md` → `INTEGRANTES_DEFECTO` en `.env` → `NOMBRE_ESTUDIANTE` en `.env` → fallback `"Autor"`.
3. **Encabezados, Preprint y Paginación Idempotente (`configurar_pagina` / `aplicar_portada`):**
   - Activa `different_first_page_header_footer = True` para mantener la portada limpia.
   - En modo `articulo` (`paper`), renderiza cabecera directa en página 1 con resumen regular, palabras clave, línea opcional de `enlaces` (GitHub/Web), pie de página 1 con separador superior y `contacto` (correspondencia), *running header* centrado desde página 2 y numeración de página centrada al pie.
   - En modo `portada`, inserta `imagen_encabezado` (si existe) o `encabezado_texto` desde página 2 junto con `PAGE` a la derecha, y renderiza `banner_inferior` al pie de la carátula si el tema lo define.

---

## 3. Trazabilidad de Rúbricas (`titulo_seccion` y `marcar_transversal`)

Para que cualquier documento generado con un tema institucional o técnico pase la auditoría estática (`./tareas comprobar`), el motor inyecta estilos nativos `Heading 1..3` y marcadores XML (`w:bookmarkStart`):

```python
from plantillas import formato_institucional as inst

doc = inst.nuevo_documento_tematico(
    titulo="Especificación de Arquitectura",
    subtitulo="RFC-01",
    tema="apa7",
    incluir_indice=True,
)
inst.titulo_seccion(doc, "1. Alcance y Requisitos", nivel=1, criterios="C1")
inst.parrafo(doc, "Cuerpo con **negrita**, *cursiva* y `código inline`.")
inst.marcar_transversal(doc, "C4")
```

> [!IMPORTANT]
> En temas con portada separada (`estilo_portada: "portada"`), `marcar_transversal()` debe invocarse después del salto de página de la portada. En temas de cabecera directa (`estilo_portada: "articulo"`, como `paper`), el cuerpo inicia directamente en la página 1 y el auditor `comprobar.py` analiza desde la primera sección `Heading` sin saltar contenido antes de `Referencias`.

---

## 4. Motor Matemático OMML Vectorial (`plantillas/wordml/omml.py`)

El módulo `plantillas/wordml/omml.py` (re-exportado por `formato_institucional` y `apa_docx`) convierte expresiones matemáticas y lógicas en nodos **Office Math Markup Language (OMML)** nativos (`<m:oMathPara><m:oMath>`), compatibles con Microsoft Word y LibreOffice Writer:

* **Normalización Automática LaTeX → Unicode (`normalizar_latex_a_unicode`):** traduce comandos LaTeX (`\forall`, `\exists`, `\land`, `\lor`, `\implies`, `\in`, `\cup`, `\times`, `\frac`, `\sqrt`, `\sqcap`, `\sqsubseteq`, `\text{}`, `\mathcal{}`, `\Big(`, letras griegas, etc.) a símbolos Unicode compatibles con Cambria Math, evitando caracteres rotos (`¿`) al exportar a PDF.
* **Conversión a OMML (`texto_a_omml`):** transforma exponentes (`2^n`, `R^-`), subíndices (`x_i`) y super/subíndices combinados en estructuras `<m:sSup>`, `<m:sSub>` y `<m:sSubSup>`, respetando bloques OMML crudos cuando se suministran directamente.
* **Segmentación Inteligente (`dividir_formula_larga`):** divide fórmulas mayores a 75 caracteres sobre conectivas lógicas (`⇒`, `⟹`, `→`, `⇔`, `⟺`, `≡`, `⊑`, `∧`, `∨`) en renglones centrados consecutivos.

---

## 5. Bloques Editoriales Universales (`plantillas/wordml/bloques.py`)

`plantillas/wordml/bloques.py` centraliza los componentes editoriales agnósticos del tema:

* `agregar_texto_enriquecido()`: procesa `***negrita cursiva***`, `**negrita**`, `*cursiva*`, `` `código inline` ``, superíndices (`^n`) y subíndices (`_{sub}`) en runs nativos de Word sin fugas de sintaxis Markdown.
* `parrafo_estructurado()`: fragmenta saltos de línea `\n` en párrafos independientes y aplica sangría francesa en viñetas (`•`, `-`, `*`), previniendo el estiramiento tipográfico en texto justificado.
* `enunciado_formal()`: presenta consignas y enunciados sobre el lienzo limpio (sangría 0.25", etiqueta en negrita y texto en cursiva, sin recuadros ni barras laterales).
* `tabla_academica()`: genera tablas con layout fijo (`w:tblLayout="fixed"`) y anchos proporcionales en estilo `apa` o `grid`.
* `resumen_ejecutivo()`, `insertar_indice_automatico()`, `caja_captura_evidencia()`, `codigo_bloque()` y `aplicar_metadatos()`.
