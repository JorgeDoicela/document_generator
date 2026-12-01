# -*- coding: utf-8 -*-
"""La rúbrica de una tarea: leerla de TAREA.md, importarla del .docx del
docente y volver a escribirla.

En TAREA.md la rúbrica es una tabla con estas columnas:

    | ID | Criterio | Puntaje | Dónde se cumple |

El ID (C1, C2...) es lo que conecta cada criterio con el documento: en
generar_documento.py, `titulo(doc, "...", 1, criterios="C1")` marca la sección
que lo cubre, y `tareas.py comprobar` lo verifica en el .docx generado. Las
tablas antiguas sin columna ID siguen funcionando: los IDs se asignan por
orden.
"""
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import ficha
else:
    from . import ficha

ENCABEZADO = ("ID", "Criterio", "Puntaje", "Dónde se cumple")

# Criterios que no corresponden a una sección sino a todo el documento.
_TRANSVERSAL = re.compile(
    r"ortograf|redacci|gram[aá]tic|formato|presentaci|normas apa|\bapa\b|puntualidad|"
    r"entrega a tiempo|coherencia|cohesi[oó]n|estilo|limpieza",
    re.I,
)
_REFERENCIAS = re.compile(r"referencia|bibliograf|\bcita|fuentes", re.I)


@dataclass
class Criterio:
    id: str
    texto: str
    puntaje: float | None = None
    donde: str = ""

    @property
    def de_referencias(self) -> bool:
        return bool(_REFERENCIAS.search(self.texto))

    @property
    def transversal(self) -> bool:
        return bool(_TRANSVERSAL.search(self.texto)) and not self.de_referencias


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower().strip()


def numero(texto: str | None) -> float | None:
    """'2,5 pts' → 2.5; '20 %' → 20.0; '' → None."""
    if not texto:
        return None
    m = re.search(r"\d+(?:[.,]\d+)?", texto)
    return float(m[0].replace(",", ".")) if m else None


def formatear_puntaje(valor: float | None) -> str:
    if valor is None:
        return ""
    return str(int(valor)) if valor == int(valor) else f"{valor:g}".replace(".", ",")


def _columnas(encabezados: list[str]) -> dict:
    """Identifica qué columna es cada cosa a partir de los encabezados."""
    cols = {}
    for i, enc in enumerate(encabezados):
        e = normalizar(enc)
        if "id" not in cols and e in ("id", "#", "no", "no.", "n", "nº", "n°", "num", "item"):
            cols["id"] = i
        elif "donde" not in cols and e.startswith("donde"):
            cols["donde"] = i
        elif "puntaje" not in cols and (
            re.search(r"puntaje|puntos|pts|peso|valor|ponderaci|%|nota|calificaci", e)
            or "puntaje" in re.sub(r"\s+", "", e)
        ):
            cols["puntaje"] = i
        elif "criterio" not in cols and re.search(r"criterio|descripci|indicador|aspecto|elemento|dimensi", e):
            cols["criterio"] = i
    return cols


def _desde_filas(encabezados: list[str], filas: list[list[str]]) -> list[Criterio]:
    cols = _columnas(encabezados)
    if "criterio" not in cols:
        return []
    criterios: list[Criterio] = []
    for fila in filas:
        def celda(clave: str, f: list[str] = fila) -> str:
            i = cols.get(clave)
            return ficha.sin_comentarios(f[i]) if i is not None and i < len(f) else ""
        texto = celda("criterio")
        if not texto or normalizar(texto) in ("total", "puntaje total", "nota final"):
            continue
        ident = celda("id").upper() or f"C{len(criterios) + 1}"
        if not re.fullmatch(r"[A-Z0-9]+", ident):
            ident = f"C{len(criterios) + 1}"
        criterios.append(Criterio(ident, texto, numero(celda("puntaje")), celda("donde")))
    return criterios



# --------------------------------------------------------------------------
# TAREA.md
# --------------------------------------------------------------------------
def _tabla_rubrica(texto: str):
    lineas = texto.splitlines()
    rango = ficha.seccion(texto, "Rúbrica")
    if rango is None:
        return lineas, None
    for t in ficha.tablas(lineas, *rango):
        if "criterio" in _columnas(t[2]):
            return lineas, t
    return lineas, None


def leer(ruta_tarea: Path) -> list[Criterio]:
    """Criterios de la tabla de la sección '## Rúbrica' de TAREA.md."""
    texto = Path(ruta_tarea).read_text(encoding="utf-8")
    _, t = _tabla_rubrica(texto)
    return _desde_filas(t[2], t[3]) if t else []


def como_tabla(criterios: list[Criterio]) -> list[str]:
    lineas = ["| " + " | ".join(ENCABEZADO) + " |", "|---|---|---|---|"]
    for c in criterios:
        celdas = (c.id, c.texto, formatear_puntaje(c.puntaje), c.donde)
        lineas.append("| " + " | ".join(ficha.escapar_celda(x) for x in celdas) + " |")
    return lineas


def escribir(ruta_tarea: Path, criterios: list[Criterio]) -> None:
    """Sustituye la tabla de la rúbrica de TAREA.md (o la añade si no hay)."""
    ruta_tarea = Path(ruta_tarea)
    texto = ruta_tarea.read_text(encoding="utf-8")
    lineas, t = _tabla_rubrica(texto)
    nueva = como_tabla(criterios)
    if t:
        lineas[t[0]:t[1]] = nueva
    else:
        rango = ficha.seccion(texto, "Rúbrica")
        if rango is None:
            lineas += ["", "## Rúbrica", ""] + nueva
        else:
            fin = rango[1]
            while fin > rango[0] and not lineas[fin - 1].strip():
                fin -= 1
            lineas[fin:fin] = [""] + nueva
    ruta_tarea.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")


# --------------------------------------------------------------------------
# Importar del documento del docente
# --------------------------------------------------------------------------
def _maximo(textos) -> float | None:
    valores: list[float] = [v for t in textos if (v := numero(t)) is not None]
    return max(valores) if valores else None


def _extraer_criterios_de_filas(
    encabezados: list[str],
    filas_datos: list[list[str]],
    *,
    unir_saltos_criterio: bool = False,
) -> list[Criterio]:
    """Extrae una lista de Criterio desde encabezados y filas de una tabla de rúbrica."""
    cols = _columnas(encabezados)
    if "criterio" not in cols:
        if _maximo(encabezados[1:]) is None:
            return []
        cols = {"criterio": 0}
    criterios: list[Criterio] = []
    idx_crit = cols["criterio"]
    for fila in filas_datos:
        if idx_crit >= len(fila):
            continue
        raw_crit = fila[idx_crit] or ""
        texto = " ".join(raw_crit.split()) if unir_saltos_criterio else raw_crit.split("\n")[0].strip()
        if not texto or normalizar(texto) in ("total", "puntaje total", "nota final"):
            continue
        if "puntaje" in cols and cols["puntaje"] < len(fila):
            puntaje = numero(fila[cols["puntaje"]])
        else:
            otras = [c for i, c in enumerate(fila) if i != idx_crit]
            puntaje = _maximo(otras) or _maximo(encabezados[1:])
        criterios.append(Criterio(f"C{len(criterios) + 1}", texto, puntaje))
    return criterios


def importar_docx(ruta: Path) -> list[Criterio]:
    """Busca la tabla de rúbrica en un .docx del docente.

    Reconoce dos formas habituales:
      - tabla simple: columnas Criterio | Puntaje (| ...);
      - matriz de niveles: Criterio | Excelente (4) | Bueno (3) | ...; el
        puntaje del criterio es el valor más alto de su fila o, si las celdas
        no traen números, el más alto de los encabezados.
    """
    from docx import Document

    doc = Document(str(ruta))
    for tabla in doc.tables:
        filas = [[c.text.strip() for c in fila.cells] for fila in tabla.rows]
        if len(filas) < 2:
            continue
        criterios = _extraer_criterios_de_filas(filas[0], filas[1:], unir_saltos_criterio=False)
        if criterios:
            return criterios
    return []


def importar_pdf(ruta: Path) -> list[Criterio]:
    """Busca y extrae la tabla de rúbrica en un .pdf del docente usando PyMuPDF.

    Soporta tablas simples, matrices de niveles y rúbricas partidas entre páginas
    consecutivas (fusionando automáticamente continuaciones de celdas divididas).
    """
    try:
        import pymupdf  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Para importar rúbricas desde PDF se requiere PyMuPDF. Instálalo con: pip install pymupdf"
        ) from exc

    tablas_por_pagina: list[tuple[int, list[list[str]]]] = []
    with pymupdf.open(str(ruta)) as doc:
        for idx_pag, page in enumerate(doc):
            try:
                finder = page.find_tables()
                tablas = list(finder.tables) if finder else []
            except Exception:
                tablas = []
            for tbl in tablas:
                raw_rows = tbl.extract() or []
                filas_limpias = [
                    [(" ".join((celda or "").split())) for celda in fila]
                    for fila in raw_rows
                ]
                if filas_limpias:
                    tablas_por_pagina.append((idx_pag, filas_limpias))

    for i, (pag_ini, filas) in enumerate(tablas_por_pagina):
        if len(filas) < 2:
            continue
        encabezados = filas[0]
        cols = _columnas(encabezados)
        if "criterio" not in cols and _maximo(encabezados[1:]) is None:
            continue

        num_cols = len(encabezados)
        idx_crit = cols.get("criterio", 0)
        filas_combinadas = list(filas[1:])
        ultima_pag = pag_ini

        # Fusionar continuaciones en páginas inmediatamente siguientes con el mismo número de columnas
        for pag_sig, filas_sig in tablas_por_pagina[i + 1 :]:
            if pag_sig > ultima_pag + 1:
                break
            if not filas_sig or len(filas_sig[0]) != num_cols:
                break
            # Si repite la cabecera exacta de la rúbrica, saltarla
            inicio_sig = 1 if [normalizar(c) for c in filas_sig[0]] == [normalizar(c) for c in encabezados] else 0
            for fila_s in filas_sig[inicio_sig:]:
                if not fila_s[idx_crit] and filas_combinadas:
                    # Continuación vertical de la última fila previa
                    for col_i in range(num_cols):
                        if fila_s[col_i]:
                            prev = filas_combinadas[-1][col_i]
                            filas_combinadas[-1][col_i] = f"{prev} {fila_s[col_i]}".strip()
                else:
                    filas_combinadas.append(fila_s)
            ultima_pag = pag_sig

        criterios = _extraer_criterios_de_filas(encabezados, filas_combinadas, unir_saltos_criterio=True)
        if criterios:
            return criterios
    return []


def importar(ruta: Path | str) -> list[Criterio]:
    """Importa una rúbrica desde un archivo .docx o .pdf detectando el formato automáticamente."""
    archivo = Path(ruta)
    ext = archivo.suffix.lower()
    if ext == ".docx":
        return importar_docx(archivo)
    if ext == ".pdf":
        return importar_pdf(archivo)
    raise ValueError(f"Formato no soportado para importar rúbrica: {archivo.suffix or '(sin extensión)'}. Usa .docx o .pdf.")
