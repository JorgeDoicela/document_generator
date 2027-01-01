# Especificación del CLI `tareas`

El punto de entrada unificado de la herramienta es el despachador de línea de comandos `tareas` (entrypoint en `plantillas/tareas.py`, invocado mediante `./tareas` en Linux/macOS, `.venv\Scripts\python.exe plantillas\tareas.py` en Windows o el comando de terminal `tareas` si el paquete editable está activo en el entorno virtual).

### Arquitectura Interna del CLI
La lógica interna del CLI se encuentra desacoplada en controladores de dominio bajo `plantillas/cli/`:
* `plantillas/cli/comandos_gestion.py`: Subcomandos administrativos (`verificar`, `materia`, `tarea`, `marcar`).
* `plantillas/cli/comandos_documentales.py`: Subcomandos de compilación e inspección (`rubrica`, `esqueleto`, `generar`, `compilar`, `comprobar`, `verificar-citas`, `auditar`).
* `plantillas/cli/comandos_temas.py`: Subcomandos de identidad visual y catálogo de estilos (`temas`, `estilos`).
* `plantillas/cli/servicio_pdf.py`: Servicio aislado de conversión a PDF con LibreOffice headless (`convertir_pdf`, `cmd_pdf`, `auditar_pdf_visual`) y gestión de timeouts/cuotas de disco.
* `plantillas/cli/tablas.py`: Renderizado y formateo de la tabla de avance (`estado`).
* `plantillas/tareas.py`: Despachador ligero, definidor del árbol `argparse` y helpers compartidos (`slug_titulo`, `tipo_por_codigo`, `ruta_relativa`, `python_del_repo`, `cmd_pdf`).

---

## 1. Estructura General de Invocación

```bash
tareas <subcomando> [opciones] [argumentos...]
```

### Códigos de Retorno del Proceso:
* `0`: Ejecución exitosa sin errores bloqueantes.
* `1`: Fallo de validación, error de sintaxis en rúbrica o criterios sin cubrir en auditoría.
* `2`: Error de configuración (`.env` faltante o incompleto).


---

## 2. Referencia Exhaustiva de Subcomandos

### 1. `verificar`

Audita el entorno de ejecución, herramientas externas y directivas de seguridad.

* **Sintaxis:** `tareas verificar`
* **Comprobaciones:**
  - Existencia y completitud de las variables en `.env`.
  - Intérprete Python de `.venv/` en la raíz.
  - Dependencias obligatorias (`python-docx`, `Pillow`, `lxml`, `pypdf`, `pymupdf`).
  - Detección del ejecutable `soffice` de LibreOffice.
  - Disponibilidad de backends científicos opcionales (`LaTeX` y `Typst`).
  - Aislamiento de `.env` y workspace privado fuera de Git, y estado de `core.hooksPath` (`.githooks`).

---

### 2. `materia`

Inicializa la carpeta y ficha de una nueva asignatura académica.

* **Sintaxis:** `tareas materia <carpeta> "<Nombre Completo>"`
* **Argumentos:**
  - `<carpeta>`: Nombre de la carpeta en minúsculas con guiones dentro de `materias/` (ej. `seguridad-redes`).
  - `"<Nombre Completo>"`: Nombre oficial de la cátedra (ej. `"Seguridad de Redes y Comunicaciones"`).
* **Artefactos Creados:** `materias/<carpeta>/MATERIA.md` con plantilla de docente, reglas y tabla de tareas.

---

### 3. `tarea`

Crea la estructura de una tarea dentro de una materia existente.

* **Sintaxis:** `tareas tarea <materia> <código> "<Título Corto>" [--tipo <tipo>] [--enunciado <archivo>] [--modalidad {individual,grupal}] [--grupal] [--grupo <nombre>] [--integrantes <lista>] [--estudiante <nombre>] [--formato <tema>]`
* **Argumentos y Opciones:**
  - `<materia>`: Nombre de la carpeta de la materia.
  - `<código>`: Código identificador (solo letras, números, `.`, `_` o `-`). Los prefijos `A` (Actividad), `P` (Práctica) y `E` (Evaluación) se deducen automáticamente; para otros prefijos (p. ej. `TP1`, `CP1`) usa `--tipo {actividad,practica,evaluacion,otro}` o se asigna `otro`.
  - `"<Título Corto>"`: Título del tema.
  - `--enunciado` / `-e <archivo>`: Copia un PDF o DOCX de enunciado/rúbrica directamente a `enunciado/` al crear la tarea.
  - `--modalidad {individual,grupal}`: Declara explícitamente el régimen de autoría (por defecto `individual`).
  - `--grupal`: Atajo para configurar la tarea en modalidad grupal.
  - `--grupo "<nombre>"`: Identificador del grupo (ej. `"Grupo 1"`).
  - `--integrantes "<lista>"`: Nombres de integrantes separados por comas.
  - `--estudiante "<nombre>"`: Nombre del estudiante para modalidad individual (sobrescribe `NOMBRE_ESTUDIANTE` del `.env`).
  - `--formato` / `--tema`: Preset oficial (`apa7`, `paper`) o tema JSON en `themes/` o `themes/local/`.
* **Artefactos Creados:**
  - `materias/<materia>/<CODIGO>_<Titulo_Corto>/`
  - `TAREA.md` (ficha con rúbrica base, modalidad y metadatos de autoría).
  - `enunciado/` (directorio para PDFs/DOCXs oficiales).
  - `capturas/` (directorio para capturas de ejecución real).
  - `insumos/` (directorio para borradores, apuntes y aportes de equipo).
  - `generar_documento.py` (script base de compilación adaptado a la modalidad).

---

### 4. `rubrica`

Inspecciona la rúbrica registrada en `TAREA.md` o importa una rúbrica oficial desde un documento Word (`.docx`) o PDF (`.pdf`) del docente.

* **Sintaxis:** `tareas rubrica <ruta_tarea> [--importar <archivo.docx|pdf>] [--forzar]`
* **Opciones:**
  - `--importar <archivo>`: Parsea las tablas del documento `.docx` o `.pdf` especificado (fusionando tablas PDF partidas entre páginas consecutivas mediante PyMuPDF), detecta filas de criterios y puntajes, y sobreescribe la sección `## Rúbrica` de `TAREA.md`.
  - `--forzar`: Sustituye los criterios existentes en `TAREA.md` aunque ya haya una rúbrica previa registrada.
* **Salida sin opciones:** Imprime en terminal la tabla de criterios, su puntaje y su peso porcentual calculado.

---

### 5. `esqueleto`

Reescribe `generar_documento.py` estructurando una sección por cada criterio de la rúbrica.

* **Sintaxis:** `tareas esqueleto <ruta_tarea> [--palabras N] [--forzar]`
* **Opciones:**
  - `--palabras N`: Extensión total orientativa del documento (por defecto 1500 palabras o lo estipulado en `TAREA.md`).
  - `--forzar`: Sobreescribe el archivo `generar_documento.py` incluso si ya contiene código previo (genera respaldo `.bak`).
* **Comportamiento:** Cada criterio recibe una sección marcada con `criterios="C1"` y una cuota orientativa de palabras proporcional a su peso.

---

### 6. `generar`

Compila el documento (desde `generar_documento.py` o `documento.md`), ejecuta la auditoría estática contra la rúbrica y exporta a PDF.

* **Sintaxis:** `tareas generar <ruta_tarea> [--desde-md] [--motor docx|latex|typst] [--tema TEMA] [--citas ESTILO] [--verificar-citas] [--sin-pdf]`
* **Opciones:**
  - `--desde-md`: Compila `documento.md` mediante el compilador declarativo Markdown/YAML en lugar de ejecutar `generar_documento.py` (también se activa automáticamente si existe `documento.md` sin `generar_documento.py`, o al indicar `--motor latex|typst`).
  - `--motor {docx,latex,typst}`: Motor de salida al compilar `documento.md` (por defecto `docx`).
  - `--tema TEMA`: Sobrescribe el tema documental declarado al compilar desde `documento.md`.
  - `--citas {apa7,ieee,vancouver}`: Sobrescribe el estilo de citación al compilar desde `documento.md`.
  - `--verificar-citas`: Valida en línea la autenticidad de las referencias bibliográficas en cualquiera de los tres motores.
  - `--sin-pdf`: Omite la compilación a PDF, generando únicamente el archivo fuente (`.docx`, `.tex` o `.typ`) y validando la rúbrica.
* **Comportamiento:**
  1. Ejecuta el intérprete Python sobre `generar_documento.py` o compila `documento.md` mediante el motor seleccionado (`docx`, `latex` o `typst`). En `--desde-md`, hereda automáticamente `modalidad`, `grupo`, `integrantes` y `docente` desde `TAREA.md`/`.env` y aplica la nomenclatura estándar de entregable (`<CODIGO>_<Titulo>_<SUFIJO|Grupo>.<ext>`) salvo que el frontmatter declare `salida:`.
  2. Ejecuta `comprobar()` (WordML) o `comprobar_ir()` (LaTeX/Typst) validando rúbrica, pendientes y citas.
  3. Actualiza la columna "Dónde se cumple" en `TAREA.md`.
  4. Si la comprobación pasa sin errores y no se indicó `--sin-pdf`, exporta el PDF final.

---

### 7. `comprobar`

Audita el entregable generado (`.docx`, o `.tex`/`.typ` junto a `documento.md`) frente a los criterios de la rúbrica sin compilar de nuevo.

* **Sintaxis:** `tareas comprobar [<ruta_tarea>] [--docx <archivo>] [--actualizar] [--verificar-citas] [--todas]`
* **Opciones:**
  - `--docx <archivo>`: Permite señalar explícitamente un `.docx` concreto en lugar de usar la detección automática.
  - `--actualizar`: Escribe los resultados de la auditoría directamente en la columna "Dónde se cumple" de `TAREA.md`.
  - `--verificar-citas`: Ejecuta además la verificación en línea de referencias sobre el `.docx` o sobre `documento.md`.
  - `--todas`: Si se especifica, delega automáticamente en `auditar` inspeccionando todas las tareas del repositorio.
* **Salida:** Reporte detallado de cumplimiento (`[ok]`, `[falta]`), recuento de palabras por sección, balance de pesos, citas sin referencia, frescura frente a `.md`/`.pdf` y marcas de contenido pendiente.

---

### 8. `auditar`

Ejecuta una auditoría estática global recursiva de todas las tareas académicas del repositorio en una sola ejecución, soportando entregables `.docx`, `.tex` y `.typ`.

* **Sintaxis:** `tareas auditar [<materia>] [--actualizar]`
* **Opciones:**
  - `<materia>`: Limita la auditoría masiva a una asignatura específica (por defecto audita todas).
  - `--actualizar`: Actualiza la columna "Dónde se cumple" en cada `TAREA.md` evaluada.
* **Comportamiento:**
  - Inspecciona cada directorio con `TAREA.md`.
  - Valida la existencia del entregable (`.docx`, `.tex` o `.typ`), cobertura del 100% de rúbrica, citas bibliográficas y ausencia de marcadores pendientes.
  - Imprime una tabla consolidada con métricas agregadas por tarea.
  - Devuelve código de salida `0` si todos los entregables están conformes o `1` si existe al menos un error bloqueante.


---

### 9. `pdf`

Convierte de forma aislada uno o más archivos `.docx` a PDF utilizando LibreOffice.

* **Sintaxis:** `tareas pdf <archivo.docx | ruta_tarea>`
* **Mecanismos de Seguridad y Pre-Auditoría Visual (`plantillas/cli/servicio_pdf.py`):**
  - Aislamiento de árbol de procesos multiplataforma: `start_new_session` / límite `RLIMIT_FSIZE` de 2 GiB (`LO_LIMITE_BYTES`) en POSIX, y `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` con terminación de árbol vía `taskkill /F /T` en Windows.
  - Timeout de 300 segundos (`LO_TIMEOUT`) por archivo para evitar bloqueos si LibreOffice entra en bucle por XML mal formado.
  - Perfil de usuario temporal único por ejecución bajo `plataforma.directorio_cache_base() / "lo-tmp"` (`~/.cache/lo-tmp` en POSIX o `%LOCALAPPDATA%\document_generator\lo-tmp` en Windows) para permitir conversiones concurrentes sin colisionar con sesiones interactivas de LibreOffice.
  - **Pre-auditoría visual determinística (`auditar_pdf_visual`):** al finalizar cada conversión fuera de entorno de pruebas, inspecciona el PDF con `pymupdf` e informa total de páginas, páginas en blanco (ignorando márgenes de encabezado/pie del 12 % superior/inferior), caracteres rotos (`U+FFFD`) y listado de páginas con figuras en el cuerpo.

---

### 10. `estado`

Muestra una tabla unificada con el estado de avance y cobertura de todas las materias.

* **Sintaxis:** `tareas estado [<materia>] [--todas]`
* **Opciones:**
  - `<materia>`: Filtra las tareas pertenecientes a una única asignatura.
  - `--todas`: Incluye tareas ya entregadas (por defecto oculta las tareas con estado `entregada`).

---

### 11. `marcar`

Transiciona el estado de una tarea sincronizando simultáneamente `TAREA.md` y la ficha `MATERIA.md` de la materia.

* **Sintaxis:** `tareas marcar <ruta_tarea> <estado> [--forzar]`
* **Argumentos:**
  - `<estado>`: `pendiente`, `lista` o `entregada`.
* **Opciones:**
  - `--forzar`: Permite marcar como `lista` incluso si la auditoría estática arroja errores o avisos pendientes.

---

### 12. `temas`

Gestiona los temas documentales del framework (`plantillas/estilos/temas.py`, `plantillas/estilos/extractor_tema.py` y `plantillas/estilos/preview_tema.py`): lista los presets y temas locales disponibles, genera moldes `theme.json`, extrae automáticamente el formato desde cualquier `.docx` o `.pdf` de referencia o genera muestras visuales de validación.

* **Sintaxis:**
  ```bash
  tareas temas
  tareas temas --crear <nombre> [--base <preset>] [--local]
  tareas temas --extraer <archivo.docx|pdf> [--nombre <slug>] [--compartido]
  tareas temas --preview <tema|todos> [--salida|-o <ruta>] [--citas apa7|ieee|vancouver] [--sin-pdf]
  ```
* **Opciones:**
  - *(sin opciones)*: Imprime los presets oficiales (`apa7`, `paper`) y los temas detectados en `themes/` y `themes/local/`.
  - `--crear <nombre>`: Crea un archivo `theme.json` editable heredando del preset `--base` (`apa7` por defecto; también admite `paper` y sus alias `arxiv`/`preprint`). Con `--local`, lo guarda en `themes/local/` (ignorado por Git).
  - `--extraer <archivo.docx|pdf>`: Analiza el OpenXML de un `.docx` o la geometría, tipografía, trazos vectoriales e imágenes de un `.pdf` (componiendo encabezados multiparte a 300 DPI cuando corresponde) e infiere márgenes, tipografía, interlineado, color primario, estilo de portada (`portada`/`articulo`), estilo de tabla (`grid`/`apa`) e imágenes embebidas (`header`, `logo_portada`, `banner_inferior`), generando el `theme.json` en `themes/local/<slug>/` por defecto (o en `themes/<slug>/` con `--compartido`).
  - `--nombre <slug>`: Identificador explícito del tema al usar `--extraer` (si se omite, se deriva del nombre del archivo).
  - `--preview <tema|todos>`: Genera un documento de muestra en `.pdf` (o `.docx` con `--sin-pdf`) en `themes/.previews/` (o en `--salida`) para validar visualmente portada/cabecera, tipografía, OMML, tablas, código y referencias del tema (incluyendo `apa7` y `paper`). Con `todos` previsualiza `paper` y los temas personalizados sin duplicar `apa7`.

---

### 13. `compilar`

Compila cualquier archivo Markdown con frontmatter YAML mediante el motor seleccionado (`docx`, `latex` o `typst`) sin necesidad de escribir scripts Python.

* **Sintaxis:** `tareas compilar <archivo.md> [--motor docx|latex|typst] [--salida <ruta>] [--tema TEMA] [--citas apa7|ieee|vancouver] [--verificar-citas] [--sin-pdf]`
* **Opciones:**
  - `--motor`: Motor de salida (`docx` por defecto; `latex` genera `.tex` + `_referencias.bib` + PDF con `tectonic`/`xelatex`; `typst` genera `.typ` + `_referencias.bib` + PDF con `typst`).
  - `--salida` / `-o`: Ruta personalizada del archivo de salida (por defecto usa el nombre del `.md` o el campo `salida:` del frontmatter).
  - `--tema`: Sobrescribe el tema declarado en el frontmatter (`apa7`, `paper`, `ieee` o tema JSON).
  - `--citas`: Sobrescribe el estilo de citación (`apa7`, `ieee` o `vancouver`).
  - `--verificar-citas`: Valida en línea la autenticidad de DOIs, URLs y referencias declaradas en cualquiera de los tres motores.
  - `--sin-pdf`: Genera únicamente el archivo fuente (`.docx`, `.tex` o `.typ`) sin compilar a PDF.
* **Comportamiento:** En los tres motores (`docx`, `latex` y `typst`), si en la carpeta del `.md` existe un archivo `TAREA.md`, ejecuta automáticamente la auditoría de rúbrica (`comprobar()` en `docx` o `comprobar_ir()` en `latex`/`typst`) y actualiza la columna "Dónde se cumple". Con `--verificar-citas`, valida en línea las referencias declaradas en el documento en cualquiera de los tres motores.

---

### 14. `estilos`

Lista en consola todos los estilos seleccionables por tipo de elemento (tablas, terminales CLI, bloques de código, citación, temas documentales y modalidad de portada) o genera un muestrario visual comparativo en `.docx` y `.pdf`.

* **Sintaxis:**
  ```bash
  tareas estilos
  tareas estilos --catalogo [--tema TEMA] [--salida <archivo.docx>] [--sin-pdf]
  ```
* **Opciones:**
  - *(sin opciones)*: Imprime cada elemento configurable, sus valores aceptados, descripción visual y archivos/parámetros donde se selecciona.
  - `--catalogo` (`--visual`): Compila el muestrario comparativo (`themes/.previews/catalogo_estilos.pdf`, eliminando el `.docx` temporal salvo que se use `--sin-pdf` o `--salida`) renderizando tablas `apa` vs `grid`, terminales `light` vs `dark`, tarjeta académica, bloques de código `light`/`dark`/minimalista, citas `apa7`/`ieee`/`vancouver`, bloques OMML y temas del entorno.
  - `--tema TEMA`: Tema base aplicado al documento catálogo (`apa7` por defecto).
  - `--salida` / `-o`: Ruta personalizada del `.docx` de salida.
  - `--sin-pdf`: Omite la exportación a PDF con LibreOffice.

---

### 15. `verificar-citas`

Audita en línea la autenticidad y existencia real de las referencias bibliográficas extraídas de un `.docx`, un archivo `.md` declarativo o una carpeta de tarea (con `.docx` o `documento.md`), previniendo citas alucinadas por modelos de IA. También puede activarse directamente con `--verificar-citas` en `generar`, `compilar` (en los 3 motores: `docx`, `latex` y `typst`) y `comprobar`.

* **Sintaxis:**
  ```bash
  tareas verificar-citas <archivo.docx | archivo.md | carpeta_tarea> [--estricto]
  tareas comprobar <carpeta_tarea> --verificar-citas
  tareas generar <carpeta_tarea> --verificar-citas
  tareas compilar <archivo.md> --motor latex --verificar-citas
  ```
* **Comprobaciones:**
  - **DOIs (Crossref API):** Detecta DOIs inexistentes (HTTP 404) y DOIs reciclados que corresponden a otra obra distinta (`[ERROR]`).
  - **URLs (HTTP):** Detecta enlaces rotos (`404`/`410`) y dominios inexistentes (`[ERROR]`); bloqueos anti-bot (`403`/`429`) se reportan como `[AVISO]` para revisión manual.
  - **Obras sin DOI/URL (OpenAlex y OpenLibrary):** Contrasta título, autor y año; si no existe coincidencia automática concluyente, emite `[AVISO]`.
* **Opciones:**
  - `--estricto`: Devuelve código de salida `1` también ante `[AVISO]` (además de `[ERROR]`).

---

## 3. Referencia Completa de Variables de Entorno y `.env`

El módulo `plantillas/nucleo/config.py` (funciones `resolver_raiz()`, `archivo_env()`, `cargar()`, `cargar_o_salir()`, `copiar_pdf_descargas_activo()` y excepción `ConfigError`) junto con `plantillas/nucleo/plataforma.py` leen la configuración desde `.env` (en la raíz del workspace) y desde variables de entorno del sistema operativo:

| Variable | Origen | Obligatoria | Valor por Defecto | Propósito Técnico |
|---|---|---|---|---|
| `NOMBRE_ESTUDIANTE` | `.env` | Sí | — | Nombre completo del autor/estudiante para portadas individuales. |
| `INSTITUCION` | `.env` | Sí | — | Nombre de la institución educativa u organización en portadas. |
| `CARRERA` | `.env` | Sí | — | Carrera, facultad o área de pertenencia en portadas. |
| `SUFIJO_ARCHIVOS` | `.env` | Sí | — | Sufijo aplicado a entregables individuales (`<CODIGO>_<Titulo>_<SUFIJO>`). |
| `GRUPO_DEFECTO` | `.env` | No | `""` | Grupo fallback en tareas grupales si `TAREA.md` no lo declara. |
| `INTEGRANTES_DEFECTO` | `.env` | No | `""` | Lista de integrantes separada por comas como fallback grupal. |
| `TEMA_DEFECTO` | `.env` | No | `apa7` | Tema documental por defecto (`apa7`, `paper` o slug/ruta `theme.json`). |
| `ESTILO_TABLA` | `.env` / SO | No | `apa` | Estilo global de tablas (`apa` 3 líneas o `grid` cuadrícula). |
| `COPIAR_PDF_DESCARGAS` | `.env` / SO | No | `false` | Copia opt-in del PDF final a la carpeta de Descargas del sistema. |
| `DOCUMENT_GENERATOR_HOME` | SO | No | Auto-detectada | Raíz explícita del workspace cuando el paquete corre instalado como wheel. |
| `RUBRIC_DRIVEN_ENV` | SO | No | `<RAIZ>/.env` | Ruta alternativa al archivo `.env` (usada en pruebas aisladas o perfiles múltiples). |
| `SOFFICE_BIN` | SO | No | Auto-detectado | Ruta explícita al binario `soffice` de LibreOffice. |
| `LATEX_BIN` | SO | No | Auto-detectado | Ruta explícita al compilador LaTeX prioritario (`xelatex`, `lualatex`, `pdflatex`, `tectonic`). |
| `TECTONIC_BUNDLE_URL` | SO | No | Por defecto de Tectonic | URL alternativa de bundle CTAN al compilar con `tectonic`. |

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)



