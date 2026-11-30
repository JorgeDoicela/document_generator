---
name: articulos-cientificos-y-tecnicos
description: Protocolo para redactar, compilar y auditar artículos científicos (arXiv/IEEE), preprints, tesis e informes técnicos o corporativos (RFCs, propuestas, auditorías) mediante el flujo declarativo Markdown/YAML y los backends multi-motor (docx, latex y typst).
---

# Publicación Científica, Preprints e Informes Técnicos Multi-Backend

Esta skill rige la creación de documentos científicos y técnicos que trascienden las tareas universitarias estándar en Word: artículos de investigación, preprints estilo arXiv/Google Research, manuscritos IEEE a dos columnas, tesis, especificaciones técnicas (RFC) y reportes corporativos o de auditoría.

---

## 1. Matriz de Selección de Motor y Preset

Antes de redactar, elegir la combinación de motor (`--motor`) y preset (`tema:`) según el destinatario final:

| Tipo de documento | Motor recomendado | Preset / Tema | Estilo de citas | Justificación técnica |
|---|---|---|---|---|
| Artículo científico / preprint (arXiv, investigación) | `latex` o `typst` (fallback `docx`) | `paper` (alias `arxiv`, `preprint`) | `apa7` o `ieee` | Cabecera directa en pág. 1 sin portada aparte, A4, tipografía serif editorial, running header, tablas *booktabs* y LaTeX matemático nativo. |
| Paper de ingeniería / conferencia IEEE | `latex` o `typst` | `ieee` (en `latex`/`typst`) | `ieee` (`[1]`) | Maquetación nativa a 2 columnas con numeración correlativa y exportación directa de `.tex`/`.typ` + `_referencias.bib`. |
| Tesis, monografía o informe académico editable | `docx` | `apa7` o `theme.json` local | `apa7` / `vancouver` | Entregable `.docx` editable con portada formal, índice automático (TOC), ecuaciones OMML vectoriales y PDF vía LibreOffice. |
| Informe técnico, RFC, auditoría o propuesta corporativa | `docx` o `typst` | `paper` o `theme.json` extraído (`--extraer`) | `ieee` o `apa7` | Reutiliza identidad corporativa extraída desde `.docx`/`.pdf` oficial o plantilla sobria sin portada innecesaria. |

---

## 2. Estructura Declarativa Canónica (`documento.md`)

El compilador multi-backend (`plantillas/nucleo/ir_documento.py`) parsea un único archivo Markdown con frontmatter YAML y lo compila de forma determinista hacia `docx` (`markdown_docx.py`), `latex` (`backend_latex.py`) o `typst` (`backend_typst.py`).

### Frontmatter YAML Estándar

```yaml
---
titulo: "Título del Artículo o Especificación Técnica"
subtitulo: "Área, Conferencia o Código de Documento (ej. RFC-01)"
tema: paper                    # apa7 | paper | ieee | <slug-en-themes>
motor: docx                    # docx | latex | typst (sobrescribible con --motor)
estilo_citas: ieee             # apa7 | ieee | vancouver
modalidad: individual          # individual | grupal
autor: "Nombre Apellido"       # o integrantes: ["Autor 1", "Autor 2"]
institucion: "Institución / Organización"
carrera: "Departamento o Línea de Investigación"
fecha: "2026"
indice: false                  # true para tesis o informes extensos en docx
enlaces:
  - "https://github.com/org/repo"
contacto: "autor@institucion.edu"
resumen: "Resumen técnico conciso (150-250 palabras): problema, método, resultados cuantitativos y conclusión principal."
palabras_clave:
  - Palabra Clave 1
  - Palabra Clave 2
transversales: ["C5"]          # opcional: criterios transversales si existe TAREA.md
referencias:
  - clave: autor2024
    autores: ["Apellido, N."]
    anio: 2024
    titulo: "Título completo verificado"
    fuente: "Revista o Editorial"
    detalles: "12(3), 45-62"
    url: "https://doi.org/10.xxxx/xxxxx"
    tipo: articulo             # libro | articulo | informe
---
```

### Reglas de Sintaxis en el Cuerpo

1. **Encabezados y trazabilidad:** usar `#`, `##`, `###`; si existe `TAREA.md` con rúbrica, conservar los anclajes `{#C1}`, `{#C2}`, etc.
2. **Citas declarativas:** usar estrictamente `[@clave]` (parentética/numérica) o `@clave` (narrativa). Prohibido escribir referencias manuales sin declararlas en `referencias:`.
3. **Ecuaciones matemáticas:**
   - En bloque:
     ```markdown
     $$
     \mathcal{L}(\theta) = -\frac{1}{N} \sum_{i=1}^{N} y_i \log \hat{y}_i
     $$ {leyenda="Ecuación 1. Función de pérdida de entropía cruzada."}
     ```
   - El backend `latex` preserva el LaTeX nativo intacto; el backend `docx` lo normaliza automáticamente a OMML vectorial sin comandos crudos.
4. **Tablas, código y figuras:** usar tablas Markdown estándar (compiladas a *booktabs* en `paper`/`apa7` o `grid` según el tema), bloques cercados con lenguaje (` ```python `, ` ```bash `) y figuras Markdown `![Pie de figura](capturas/grafico.png)`.
5. **Sección final:** cerrar con `# Referencias` (o `# Referencias {#Cn}` cuando exista criterio específico de bibliografía).

---

## 3. Estándares de Redacción según Género

### Artículo Científico / Preprint (IMRaD)
- **Abstract / Resumen:** estructurado en una sola unidad densa (contexto, brecha, propuesta, evaluación y hallazgo clave).
- **Introducción:** planteamiento del problema, motivación cuantificable, lista explícita de contribuciones y organización del artículo.
- **Trabajo Relacionado:** contraste crítico (no lista descriptiva) frente al estado del arte reciente con tabla comparativa.
- **Metodología / Arquitectura:** formulación matemática explícita, supuestos, complejidad computacional y reproducibilidad.
- **Evaluación Experimental:** configuración de hardware/software, métricas estándar, líneas base, estudios de ablación y discusión de amenazas a la validez.
- **Conclusiones y Trabajo Futuro:** síntesis fáctica respaldada estrictamente por los resultados presentados.

### Informe Técnico / RFC / Auditoría Corporativa
- **Resumen Ejecutivo:** decisión recomendada, alcance, impacto y riesgos críticos en menos de una página.
- **Contexto y Alcance:** sistemas auditados o diseñados, restricciones operativas y exclusiones explícitas.
- **Arquitectura / Hallazgos Técnicos:** evidencia verificable (tablas de severidad, métricas, diagramas sobrios sin barras laterales de acento, salidas reales de herramientas).
- **Plan de Mitigación / Hoja de Ruta:** acciones priorizadas con criterios medibles de aceptación.

---

## 4. Compilación, Verificación Bibliográfica y Auditoría Visual

1. **Compilación independiente (cualquier `documento.md`):**
   ```bash
   ./tareas compilar ruta/documento.md --motor docx --verificar-citas
   ./tareas compilar ruta/documento.md --motor latex --verificar-citas
   ./tareas compilar ruta/documento.md --motor typst --verificar-citas
   ```
2. **Compilación dentro de una tarea con rúbrica (`TAREA.md`):**
   ```bash
   ./tareas generar materias/<materia>/<tarea> --desde-md --motor <docx|latex|typst> --verificar-citas
   ```
3. **Protocolo Obligatorio Anti-Alucinación Bibliográfica:**
   - Toda fuente declarada en `referencias:` debe existir realmente y contrastarse antes de escribirla.
   - Ejecutar `--verificar-citas` (o `./tareas verificar-citas <archivo.md|archivo.docx|tarea>`) para validar DOIs en Crossref, URLs vía HTTP y obras en OpenAlex/OpenLibrary. Tolerancia cero ante `[ERROR]`.
4. **Comportamiento sin compilador LaTeX/Typst local:**
   - Si falta `xelatex`/`tectonic` o `typst`, el framework exporta igualmente `.tex`/`.typ` + `_referencias.bib` listos para Overleaf, arXiv o compilación remota, ejecuta la auditoría completa sobre el IR (`comprobar_ir`) y termina con código `0`.
5. **Auditoría Visual Post-PDF:**
   - Cuando se genere el `.pdf`, inspeccionar visualmente las páginas críticas con `pymupdf` para confirmar ausencia de desbordes matemáticos, cortes de palabras en tablas, solapamientos en figuras o páginas huérfanas.
