# Componentes Visuales de Alta Fidelidad y Motor de Tablas Académicas

Los módulos `plantillas/wordml/tablas_docx.py` (WordML puro, sin dependencia de `Pillow`) y `plantillas/graficos/visual.py` (renderizado gráfico 300 DPI + re-exportación compatible de `tablas_docx`) proporcionan componentes visuales y tipográficos de alta fidelidad para la presentación de evidencias técnicas, ejecución de algoritmos y tablas comparativas en documentos WordML (DOCX) y PDF vectoriales.

---

## 1. Renderizado de Terminales CLI (`renderizar_terminal`)

Para evidenciar la ejecución de scripts, programas en C, entornos interactivos y pseudocódigo (ej. PSeInt CLI), el sistema implementa un motor de captura sintética a 300 DPI con super-sampling 2x y tarjeta estilo ventana de terminal moderna.

### Características Principales
* **Sanitización de Mojibake y ANSI (`sanitizar_salida_terminal`):** Erradica fallos históricos de codificación mixta (Latin-1/UTF-8) donde caracteres acentuados o especiales se corrompen en terminales de Linux (`AUTENTICACIÓN`, `contraseña`, `ÉXITO`), y limpia secuencias de escape VT100/control de cursor (`\x1b[?25h`, códigos de color, posicionamiento de cursor).
* **Resaltado Configurable (`reglas_resaltado`):** Permite pasar un diccionario propio de tokens para éxito, alerta y palabras clave o utilizar el perfil genérico `REGLAS_RESALTADO_DEFECTO`.
* **Renderizado Dual Instantáneo:**
  * **Modo Oscuro (`Temas.DARK`):** Paleta Tokyo Night / Dark Slate, óptima para lectura digital y estética de laboratorio de ciberseguridad.
  * **Modo Claro (`Temas.LIGHT`):** Paleta Slate Academic Paper, óptima para impresión física, manuales técnicos y dossiers sin consumo excesivo de tinta.

### Uso Programático

```python
from plantillas.graficos.visual import Temas, renderizar_terminal

renderizar_terminal(
    titulo_ventana="PSeInt CLI — Ejercicio 1 (Autenticación)",
    comando_mostrado="./pseint ejercicio1.psc",
    salida_lineas=res.stdout,
    ruta_salida=Path("capturas/terminal_ej1.png"),
    tema=Temas.LIGHT,  # o Temas.DARK
    prompt_user="user@workstation:~$ ",
)
```

---

## 2. Bloques de Código Fuente en WordML (`bloque_codigo_word`)

Permite insertar fragmentos de código fuente estructurado en el lienzo de WordML con apariencia de editor moderno:
* Cabecera con icono, nombre del archivo y etiqueta de lenguaje (`keep_with_next = True`).
* Protección contra cortes de página entre cabecera y código mediante `w:cantSplit` en ambas filas.
* Columna de numeración de líneas alineada a la derecha con separador vertical.
* Respeto de fuentes monoespaciadas (`Consolas` / `Inconsolata`) con espaciado compacto (1.05 líneas).
* Paleta adaptativa en modos claro (`Temas.LIGHT`) y oscuro (`Temas.DARK`). Para inspeccionar visualmente todas las variantes de tablas, terminales y código en un único documento, ejecutar `./tareas estilos --catalogo`.

```python
from plantillas.graficos.visual import Temas, bloque_codigo_word

bloque_codigo_word(
    doc,
    codigo=codigo_fuente,
    archivo="ejercicio1_autenticacion.psc",
    lenguaje="PSeInt / Pseudocódigo",
    tema=Temas.LIGHT,
)
```

---

## 3. Motor de Tablas Académicas (`tabla_estilizada` y `EstilosTabla`)

El repositorio estandariza dos estilos oficiales y excluyentes para la generación de tablas, evitando redundancias y garantizando rigor académico:

```python
class EstilosTabla:
    APA = "apa"       # Opción 1: Norma Oficial APA 7.ª edición
    GRID = "grid"     # Opción 4: Cuadrícula Institucional Completa
```

### Comparativa de Estilos Autorizados

| Atributo de Diseño | Opción 1: Norma APA 7 (`EstilosTabla.APA`) | Opción 4: Cuadrícula Institucional (`EstilosTabla.GRID`) |
|---|---|---|
| **Líneas Verticales** | **Cero líneas verticales** (prohibidas por APA 7). | Bordes en todas las divisiones de columna (`#CCCCCC`). |
| **Líneas Horizontales** | **Exactamente 3 líneas**: superior e inferior de cabecera, e inferior de cierre. | Bordes entre todas las filas de datos. |
| **Fondo de Cabecera** | Blanco / transparente limpio (sin sombreado). | Gris institucional claro (`#E8E8E8`). |
| **Rótulo Superior** | `Tabla N` en negrita arriba, seguido del título en cursiva. | Texto de título integrado o rótulo formal. |
| **Notas de Tabla** | Al pie, iniciando con `Nota.` en cursiva. | Párrafo explicativo post-tabla. |
| **Contexto de Uso** | Journals científicos, tesis, papers y asignaturas con APA 7 estricto. | Prácticas de laboratorio de ingeniería y formatos institucionales/técnicos. |

### Integración en Motores de Documento y Anchos Fijos Proporcionales

Tanto `plantillas/wordml/apa_docx.py` como `plantillas/wordml/formato_institucional.py` (vía `plantillas/wordml/bloques.py`) delegan su renderizado al motor centralizado `tabla_estilizada()`:

* **Layout Fijo en OpenXML (`w:tblLayout="fixed"`):** Toda tabla establece explícitamente `w:tblLayout w:type="fixed"`, `w:tblW`, `w:tblGrid/w:gridCol` y `w:tcW` en twips (`dxa`) por celda, asegurando fidelidad estricta entre Microsoft Word y LibreOffice Writer.
* **Cálculo Proporcional Automático (`_calcular_anchos_proporcionales`):** Cuando no se suministran `anchos=[...]`, el motor calcula automáticamente el ancho de cada columna según la longitud media y el token indivisible más largo (ej. URIs RDF o identificadores), previniendo cortes de palabra en tablas densas.
* **Tipografía Configurable y Primitivas de `tablas_docx.py`:** `tabla_academica()` / `inst.tabla()` exponen `anchos`, `tamano_cabecera` y `tamano_cuerpo`. El módulo `plantillas/wordml/tablas_docx.py` expone además `resolver_estilo_tabla()`, `set_borde_celda_especifico()`, `sombrear_celda_word()` y `agregar_texto_enriquecido_celda()` sin requerir `Pillow`.

```python
# En formato_institucional.py / bloques.py (por defecto según el tema, con anchos fijos opcionales)
inst.tabla(doc, encabezados, filas, anchos=[2.02, 1.00, 1.98, 1.50], tamano_cuerpo=7.8)

# En apa_docx.py (por defecto APA, alternable a GRID o heredado del tema activo)
tabla(doc, None, "Descripción de la tabla", encabezados, filas, estilo=EstilosTabla.GRID)
```

### Configuración Global por Variable de Entorno

Sin modificar el código de los scripts de las materias, es posible forzar el estilo de todas las tablas mediante la variable de entorno:

```bash
# Forzar Opción 1 (Norma APA 7 oficial) en toda la ejecución
export ESTILO_TABLA=apa

# Forzar Opción 4 (Cuadrícula institucional) en toda la ejecución
export ESTILO_TABLA=grid
```

---

## 4. Estándar Editorial para Organizadores Gráficos y Diagramas

Los generadores de diagramas (mapas conceptuales, diagramas de flujo comunicativo, redes semánticas, esquemas de llaves y ruedas de atributos) siguen reglas visuales estrictas de publicación científica (IEEE/APA):

* **Fondo Blanco Limpio:** El lienzo se mantiene despejado sin gradientes ni sombras pesadas.
* **Cero Líneas Decorativas bajo Títulos:** Se prohíbe el uso de líneas rojas o divisorias decorativas llamativas bajo las cabeceras de los diagramas, permitiendo que la tipografía respire de forma natural sobre el lienzo.
* **Cero Barras Laterales de Acento ("Estética IA"):** Se prohíbe el uso de franjas o barras verticales coloreadas adheridas al borde izquierdo de tarjetas o nodos (`border-l-*`). Cada nodo emplea un contorno perimetral uniforme y fino (`2 px`), fondo blanco o tinte institucional tenue, jerarquía tipográfica y un separador horizontal discreto.
* **Resolución Vectorial y Alta Definición:** Exportación obligatoria a 300 DPI (`dpi=(300, 300)`).

### Primitivas Canónicas para Diagramación Académica (`plantillas/graficos/visual.py`)

El módulo `plantillas/graficos/visual.py` expone primitivas reutilizables sobre Pillow con ajuste exacto de texto en píxeles (cero colisión con bordes):

* `envolver_texto_pil(draw, texto, fuente, ancho_max)`: envuelve cadenas respetando el ancho real en píxeles de la fuente activa.
* `dibujar_tarjeta_academica(...)`: dibuja nodos sobrios con borde uniforme, fondo limpio, cabecera tipográfica y divisor horizontal discreto.
* `dibujar_flecha(draw, origen, destino, *, color, grosor, largo_punta, ancho_punta)`: traza conectores dirigidos con punta vectorial proporcional entre nodos.
* `renderizar_flujo_horizontal(etapas, ruta_salida, *, titulo_diagrama, pie_diagrama, ancho, alto)`: compone diagramas de flujo secuenciales en múltiples etapas a 300 DPI.
* `renderizar_diagrama_marco_formal(...)` y `renderizar_diagrama_marcos_jerarquicos(...)`: generan diagramas estructurados de marcos (*frames*) y jerarquías conceptuales.

```python
from plantillas.graficos.visual import dibujar_tarjeta_academica

dibujar_tarjeta_academica(
    draw,
    caja=(x0, y0, x1, y1),
    titulo="TEXTO EXPOSITIVO",
    cuerpo="Palabra clave: Informar\nRegistro formal, definiciones y clasificación.",
    fuente_titulo=f_bold,
    fuente_cuerpo=f_reg,
    color_borde=(22, 101, 52),
    color_fondo=(240, 253, 244),
    color_titulo=(22, 101, 52),
    grosor_borde=2,
)
```

---

## 5. Nomenclatura de Entregables y Exportación a Descargas

Por defecto, `apa_docx.nombre_entregable()` y `tareas generar --desde-md` nombran los entregables en `materias/<materia>/<tarea>/` como:
* **Entregas Individuales:** `<CODIGO>_<Titulo_Corto>_<SUFIJO_ARCHIVOS>.(docx|pdf|tex|typ)` (ej. `A1_Arquitectura_Limpia_Perez_Ana.pdf`).
* **Entregas Grupales:** `<CODIGO>_<Titulo_Corto>_<Grupo>.(docx|pdf|tex|typ)` (ej. `P2_Redes_Grupo_1.pdf`).
* **Override por Consigna Docente:** Cuando la plataforma o el docente exija explícitamente una nomenclatura distinta (p. ej. `snake_case` como `nombre_apellido_tarea_practica_2.pdf` o `grupo_1_clase_practica_3.pdf`), se declara mediante `salida:` en `documento.md` o `SALIDA` en `generar_documento.py`.
* **Exportación Opt-in a Descargas:** Si `COPIAR_PDF_DESCARGAS=true` está habilitado en `.env`, se copia **un único archivo PDF** por entrega final a la carpeta Descargas del sistema, sin alias duplicados ni `.docx` temporales.

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
