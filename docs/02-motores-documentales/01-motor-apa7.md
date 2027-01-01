# Motor Documental APA 7 (`plantillas.wordml.apa_docx`)

El módulo `plantillas.wordml.apa_docx` (re-exportado en la fachada pública como `plantillas.apa_docx`) proporciona una API en Python para la composición automatizada de documentos técnicos y académicos rigurosamente apegados a las normas **APA 7 (7.ª edición)** para trabajos de estudiantes universitarios, además de aceptar cualquier `TemaDocumental` personalizado mediante el parámetro `formato`.

---

## 1. Especificación Tipográfica y Geométrica

El documento generado mediante `nuevo_documento()` configura los parámetros del estándar APA 7 a nivel de propiedades de sección y estilos predeterminados de WordML:

| Parámetro | Valor APA 7 | Implementación en `apa_docx.py` |
|---|---|---|
| Tamaño de Papel | US Letter (8.5" × 11") | `sec.page_width = Inches(8.5)`, `sec.page_height = Inches(11.0)` |
| Tipografía Global (`docDefaults`) | Times New Roman 12 pt | `w:docDefaults` (`w:rFonts` en los 4 alfabetos, `w:sz=24`, `w:lang=es-ES`) |
| Tipografía del Cuerpo | Times New Roman | `Normal.font.name = "Times New Roman"` (`w:rFonts` en los 4 alfabetos) |
| Tamaño de Fuente | 12 pt | `Normal.font.size = Pt(12)` |
| Color del Texto | Automático / Monocromático | `Normal.font.color.rgb = RGBColor(0, 0, 0)` |
| Interlineado | Doble (2.0) | `Normal.paragraph_format.line_spacing = 2.0` |
| Espaciado entre Párrafos | 0 pt antes, 0 pt después | `space_before = Pt(0)`, `space_after = Pt(0)`, `widow_control = True` |
| Sangría de Primera Línea | 0.5 pulgadas (1.27 cm) | `first_line_indent = Inches(0.5)` |
| Resumen y Palabras Clave (Sec. 2.9–2.10) | Título centrado negrita, párrafo sin sangría, `*Palabras clave:*` con sangría 0.5" | `resumen_apa(doc, texto, palabras_clave=...)` / `nuevo_documento(..., resumen=...)` |
| Cita Larga en Bloque (≥ 40 pal.) | Sangría izquierda 0.5", doble espacio, sin comillas | `cita_bloque(doc, texto, cita=...)` |
| Apéndices | Página nueva, Heading 1 centrado en negrita | `apendice(doc, titulo_apendice, letra="A")` |
| Márgenes de Página | 1 pulgada (2.54 cm) en los 4 lados | `top_margin = Inches(1.0)`, `header_distance = Inches(0.5)` |
| Numeración de Página | Esquina superior derecha continua | Campo `PAGE` en encabezado derecho en Times New Roman 12 pt (`w:fldChar`) |

---

## 2. Niveles de Encabezados con Estilos Nativos de Word

APA 7 define cinco niveles jerárquicos de encabezados. `plantillas.apa_docx` implementa los **5 niveles completos** utilizando estilos nativos de Word (`Heading 1` a `Heading 5`), asegurando compatibilidad con el panel de navegación de Word, la tabla de contenidos y el compilador declarativo Markdown (`#` a `#####`):

| Nivel APA | Formato Visual en Word | Llamada de API |
|---|---|---|
| **Nivel 1** | Centrado, Negrita, Caso de Título | `titulo(doc, "Marco Teórico", 1, criterios="C1")` |
| **Nivel 2** | Alineado a la izquierda, Negrita | `titulo(doc, "Antecedentes del Problema", 2)` |
| **Nivel 3** | Alineado a la izquierda, Negrita, Cursiva | `titulo(doc, "Revisión de Algoritmos", 3)` |
| **Nivel 4** | Sangría 0.5", Negrita, con punto final | `titulo(doc, "Complejidad Temporal", 4)` |
| **Nivel 5** | Sangría 0.5", Negrita, Cursiva, con punto final | `titulo(doc, "Caso Promedio", 5)` |

### Firma de la Función `titulo`:

```python
def titulo(
    doc: Document,
    texto: str,
    nivel: int = 1,
    criterios: Optional[Union[str, List[str]]] = None
) -> Paragraph:
    """Inserta un encabezado con estilo Heading nativo y marcadores de rúbrica invisibles."""
```

El parámetro `criterios="C1"` (o lista `criterios=["C1", "C2"]`) inserta los marcadores XML `w:bookmarkStart` correspondientes para ser auditados por `tareas comprobar`.

---

## 3. Gestor Bibliográfico (`Bibliografia`)

La clase `Bibliografia` gestiona las fuentes académicas en estilo **APA 7** por defecto (`estilo="apa7"`), además de soportar **IEEE numérico** (`estilo="ieee"`, `[1]`) y **Vancouver** (`estilo="vancouver"`, `(1)`), previniendo citas huérfanas y normalizando la puntuación final para evitar doble punto (p. ej. tras `"4.a ed."`).

```mermaid
flowchart LR
    A["bib.agregar('russell', ...)"] --> B["Cuerpo del Documento\nbib.cita('russell')\nbib.cita_narrativa('russell')"]
    B --> C["referencias(doc, bib)\n(Orden alfabético, sangría francesa, solo citadas)"]
```

### 1. Registro de Fuentes:

```python
bib = Bibliografia()

# Libro con autores múltiples
bib.agregar(
    "russell_norvig",
    ["Russell, S.", "Norvig, P."],
    2021,
    "Artificial Intelligence: A Modern Approach (4.ª ed.)",
    "Pearson",
)

# Artículo de revista o reporte institucional
bib.agregar(
    "nist_sp800",
    ["National Institute of Standards and Technology"],
    2012,
    "Computer Security Incident Handling Guide",
    detalles="Special Publication 800-61 Rev. 2",
    url="https://doi.org/10.6028/NIST.SP.800-61r2",
)
```

### 2. Citación en el Texto:

* **Cita Parentética:** `parrafo(doc, f"El razonamiento lógico es determinista {bib.cita('russell_norvig')}.")`  
  Produce: `El razonamiento lógico es determinista (Russell y Norvig, 2021).`
* **Cita Narrativa:** `parrafo(doc, f"De acuerdo con {bib.cita_narrativa('russell_norvig')}, la base de conocimiento...")`  
  Produce: `De acuerdo con Russell y Norvig (2021), la base de conocimiento...`

### 3. Generación de la Lista de Referencias:

```python
referencias(doc, bib, criterios="C4")
```

Propiedades automáticas de la lista de referencias:
* Comienza en una página nueva mediante `page_break_before=True` sobre el encabezado `Referencias` (sin párrafos vacíos que produzcan páginas en blanco; desactivable con `nueva_pagina=False`).
* Título centrado en negrita: `Referencias`.
* Ordenación alfabética estricta por primer apellido del autor principal (en `apa7`) o por orden de citación (en `ieee` y `vancouver`).
* Sangría francesa (*hanging indent*) de 0.5 pulgadas.
* Solo incluye fuentes que hayan sido citadas en el texto (o las recibidas explícitamente vía `entradas=...`).
* Si se proporciona `criterios="C4"`, vincula el criterio de bibliografía de la rúbrica a esta sección.

---

## 4. Figuras, Tablas Académicas y Fichas de Usuario

`nuevo_documento()` devuelve la tupla `(doc, figura, tabla)`, donde `figura` es un ayudante ligado a `carpeta_capturas` y `tabla` hereda el estilo de tabla del tema activo (por defecto `apa`).

### Figuras (`figura`):
```python
doc, figura, tabla = nuevo_documento(
    titulo="Análisis de Topología SOC",
    materia="Seguridad de Redes",
    salida=AQUI / "informe.docx",
    tarea=AQUI,
    formato="apa7",  # o nombre/instancia de TemaDocumental
)

figura(
    doc,
    numero=1,
    descripcion="Diagrama de red del laboratorio SOC",
    archivo="topologia.png",  # se resuelve en carpeta_capturas o ruta directa
    nota="Elaboración propia mediante captura del simulador GNS3.",
    ancho=5.5,
)
```

### Tablas (`tabla`):
```python
tabla(
    doc,
    numero=1,
    descripcion="Comparativa de rendimiento en detección de anomalías",
    encabezados=["Métrica", "Algoritmo A", "Algoritmo B"],
    filas=[
        ["Precisión", "98.4%", "91.2%"],
        ["Recall", "96.1%", "89.5%"],
        ["F1-Score", "97.2%", "90.3%"],
    ],
    anchos=[2.5, 2.0, 2.0],  # opcional; suma ~6.5 in en US Letter con margen de 1"
    estilo=None,             # None hereda del tema; admite "apa" o "grid"
)
```
Las tablas se maquetan con layout fijo (`w:tblLayout="fixed"`) en estilo APA (bordes horizontales superior, de cabecera e inferior, sin bordes verticales divisorios) o Grid según configuración.

### Fichas de Usuario (`bloques.ficha_usuario`):
Re-exportada desde `plantillas.wordml.bloques`, permite renderizar perfiles o fichas estructuradas indivisibles (`w:cantSplit`) con bordes APA sobrios, lista de tuplas `campos=[(clave, valor), ...]`, imagen opcional (`imagen`, `pie_imagen`) y separador automático posterior para evitar dos tablas consecutivas sin párrafo intermedio.

---

## 5. Portada, Modalidad y Overrides de Encabezado

La función `nuevo_documento()` soporta de forma nativa ambas modalidades de autoría universitaria y parámetros opcionales de portada y encabezado (`formato`, `resumen`, `palabras_clave`, `unidad`, `tipo_actividad`, `encabezado_titulo`, `encabezado_subtitulo`):

* **Modalidad Individual:**
  - Extrae `NOMBRE_ESTUDIANTE` de `.env` o del parámetro `nombre`.
  - Si `Modalidad: Individual` se declara explícitamente, se anulan automáticamente placeholders como `Grupo: N/A` o residuos de grupo.
  - Compone la portada clásica APA 7 de estudiante: Título, Autor único, Afiliación, Curso, Docente y Fecha.
  - El entregable se nombra: `<base>_<SUFIJO_ARCHIVOS>.docx` (ej. `A15_Titulo_Perez_Ana.docx`).
* **Modalidad Grupal:**
  - Se activa si la tarea declara `Modalidad: Grupal` en `TAREA.md`, o si se especifican `grupo` o múltiples `integrantes`.
  - Compone la portada APA 7 para múltiples autores: Título, Nombre del Grupo (ej. `Grupo 1`), lista de integrantes completa, Afiliación institucional, Materia, Docente y Fecha.
  - El entregable se nombra: `<base>_<GRUPO>.docx` (ej. `CP1_Titulo_Grupo_1.docx`).
  - Las propiedades del documento WordML (`doc.core_properties.author`) registran a todos los integrantes para preservar la autoría académica en los metadatos.

---

## 6. Utilidades Auxiliares y Catálogo de Fuentes (`fuentes_comunes.py`, `bibliografia.py`)

* **Helpers de `apa_docx.py`:** `fecha_portada()` y `fecha_hoy()` (formateo de fechas en español para portada), `transversal()`, `vinieta()`, `codigo()`, `salto_de_pagina()`, `referencia()`, `leer_fuente()` (carga de código fuente externo para incrustar en bloques), `convertir_a_grises()` (conversión de capturas a escala de grises si la consigna lo exige) y `guardar_documento()`.
* **Helpers de `plantillas/nucleo/bibliografia.py`:** `normalizar_estilo_citacion()`, `apellido_autor()`, `autor_ieee()`, `autor_vancouver()`, `clave_alfabetica()` y `unir_autores()`, encargados de la normalización de apellidos compuestos, ordenación alfabética sin diacríticos y formateo multi-estilo.
* **Catálogo de fuentes (`plantillas/nucleo/fuentes_comunes.py`):** ofrece `cargar_en_bibliografia(bib, *claves)` para registrar obras técnicas de referencia ya normalizadas directamente sobre una instancia de `Bibliografia` sin reescribir metadatos repetitivos.

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
