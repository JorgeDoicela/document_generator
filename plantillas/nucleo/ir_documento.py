# -*- coding: utf-8 -*-
"""Representación Intermedia (IR) y parser único para documentos declarativos Markdown/YAML.

Implementa la primera fase del compilador multi-backend (`docx`, `latex`, `typst`):
  1. Separa el frontmatter YAML (`--- ... ---`) del cuerpo Markdown.
  2. Parsea bloques estructurados en nodos tipados (`DocumentoIR`).
  3. Mantiene intacta la sintaxis matemática LaTeX (`$$ ... $$`), las citas declarativas
     (`[@clave]`, `[@c1; @c2]`, `@clave`) y los marcadores de rúbrica (`{#C1}`) para
     que cada backend los renderice con fidelidad nativa.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from auditoria import rubrica as rub  # type: ignore[import-not-found]
    from nucleo import bibliografia as bib_mod  # type: ignore[import-not-found]
else:
    from ..auditoria import rubrica as rub
    from . import bibliografia as bib_mod

_TITULOS_REF = {"referencias", "referencias bibliograficas", "bibliografia", "references"}
_RE_HEADING = re.compile(r"^(#{1,5})\s+(.+?)\s*$")
_RE_ATTRS = re.compile(r"\s*\{([^}]+)\}\s*$")
_RE_IMAGEN = re.compile(r'^!\[((?:\[[^\]]*\]|[^\]])*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)\s*$')
_RE_SEP_TABLA = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")
_RE_LISTA_BULLET = re.compile(r"^\s*[-*•]\s+(.+)$")
_RE_LISTA_NUM = re.compile(r"^\s*(\d+[.)])\s+(.+)$")


# --------------------------------------------------------------------------
# Nodos tipados del AST / Representación Intermedia (IR)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ReferenciaIR:
    clave: str
    autores: List[str]
    anio: str
    titulo: str = ""
    fuente: str = ""
    url: str = ""
    detalles: str = ""
    tipo: str = "libro"
    texto: str = ""


@dataclass(frozen=True)
class EncabezadoIR:
    nivel: int
    texto: str
    criterios: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class ParrafoIR:
    texto: str


@dataclass(frozen=True)
class CitaBloqueIR:
    etiqueta: str
    texto: str


@dataclass(frozen=True)
class CodigoIR:
    codigo: str
    lenguaje: str = ""


@dataclass(frozen=True)
class EcuacionIR:
    expresion: str
    leyenda: str = ""


@dataclass(frozen=True)
class TablaIR:
    encabezados: List[str]
    filas: List[List[str]]


@dataclass(frozen=True)
class FiguraIR:
    ruta: str
    alt: str
    pie: str
    numero: int


@dataclass(frozen=True)
class ListaItemIR:
    texto: str
    ordenado: bool = False
    marcador: str = ""


@dataclass(frozen=True)
class SaltoPaginaIR:
    pass


BloqueIR = Union[
    EncabezadoIR,
    ParrafoIR,
    CitaBloqueIR,
    CodigoIR,
    EcuacionIR,
    TablaIR,
    FiguraIR,
    ListaItemIR,
    SaltoPaginaIR,
]


@dataclass
class DocumentoIR:
    """Árbol intermedio completo listo para compilar hacia DOCX, LaTeX o Typst."""

    meta: Dict[str, Any]
    bloques: List[BloqueIR]
    referencias: List[ReferenciaIR] = field(default_factory=list)
    transversales: List[str] = field(default_factory=list)
    criterios_referencias: Optional[List[str]] = None
    ruta_origen: Optional[Path] = None

    @property
    def titulo(self) -> str:
        if self.meta.get("titulo"):
            return str(self.meta["titulo"])
        if self.ruta_origen is not None:
            return self.ruta_origen.stem.replace("_", " ")
        return "Documento"

    def construir_bibliografia(self, estilo_citas: str = "apa7") -> bib_mod.Bibliografia:
        bib = bib_mod.Bibliografia(estilo=estilo_citas)
        for ref in self.referencias:
            bib.agregar(
                ref.clave,
                ref.autores,
                ref.anio,
                ref.titulo,
                ref.fuente,
                url=ref.url,
                detalles=ref.detalles,
                tipo=ref.tipo,
                texto=ref.texto,
            )
        return bib


# --------------------------------------------------------------------------
# Parser YAML ligero sin dependencias externas (delega en PyYAML si existe)
# --------------------------------------------------------------------------
def _parsear_escalar(valor: str) -> Any:
    s = valor.strip()
    if not s:
        return ""
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    low = s.lower()
    if low in ("true", "yes", "sí", "si"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "none", "~"):
        return None
    if s.startswith("[") and s.endswith("]"):
        interno = s[1:-1].strip()
        if not interno:
            return []
        return [_parsear_escalar(p) for p in _dividir_csv_yaml(interno)]
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


def _dividir_csv_yaml(texto: str) -> List[str]:
    partes: List[str] = []
    actual: List[str] = []
    en_comilla: Optional[str] = None
    for ch in texto:
        if en_comilla:
            actual.append(ch)
            if ch == en_comilla:
                en_comilla = None
        elif ch in ('"', "'"):
            en_comilla = ch
            actual.append(ch)
        elif ch == ",":
            partes.append("".join(actual).strip())
            actual = []
        else:
            actual.append(ch)
    if actual:
        partes.append("".join(actual).strip())
    return [p for p in partes if p]


def _quitar_comentario_yaml(linea: str) -> str:
    en_comilla: Optional[str] = None
    for idx, ch in enumerate(linea):
        if en_comilla:
            if ch == en_comilla:
                en_comilla = None
        elif ch in ('"', "'"):
            en_comilla = ch
        elif ch == "#" and (idx == 0 or linea[idx - 1].isspace()):
            return linea[:idx].rstrip()
    return linea.rstrip()


def parsear_yaml_simple(texto: str) -> Dict[str, Any]:
    """Parsea frontmatter YAML estándar sin requerir PyYAML (delega si está instalado)."""
    try:
        import yaml  # type: ignore[import-untyped]

        cargado = yaml.safe_load(texto)
        return cargado if isinstance(cargado, dict) else {}
    except ImportError:
        pass

    lineas_crudas = [_quitar_comentario_yaml(ln) for ln in texto.splitlines()]
    lineas = [(len(ln) - len(ln.lstrip(" ")), ln.strip()) for ln in lineas_crudas if ln.strip()]

    def _parse_bloque(idx: int, indent_base: int) -> Tuple[Any, int]:
        if idx >= len(lineas):
            return {}, idx
        indent0, contenido0 = lineas[idx]
        if contenido0.startswith("- ") or contenido0 == "-":
            return _parse_lista(idx, indent0)
        return _parse_mapa(idx, indent_base)

    def _parse_mapa(idx: int, indent_base: int) -> Tuple[Dict[str, Any], int]:
        res: Dict[str, Any] = {}
        while idx < len(lineas):
            indent, cont = lineas[idx]
            if indent < indent_base or cont.startswith("- "):
                break
            if ":" not in cont:
                idx += 1
                continue
            clave, resto = cont.split(":", 1)
            clave = clave.strip().strip('"').strip("'")
            resto = resto.strip()
            idx += 1
            if resto in ("|", ">"):
                bloque_txt: List[str] = []
                while idx < len(lineas) and lineas[idx][0] > indent:
                    bloque_txt.append(lineas[idx][1])
                    idx += 1
                res[clave] = ("\n" if resto == "|" else " ").join(bloque_txt)
            elif resto == "":
                if idx < len(lineas) and lineas[idx][0] > indent:
                    val, idx = _parse_bloque(idx, lineas[idx][0])
                    res[clave] = val
                else:
                    res[clave] = ""
            else:
                res[clave] = _parsear_escalar(resto)
        return res, idx

    def _parse_lista(idx: int, indent_base: int) -> Tuple[List[Any], int]:
        items: List[Any] = []
        while idx < len(lineas):
            indent, cont = lineas[idx]
            if indent < indent_base or not (cont.startswith("- ") or cont == "-"):
                break
            cuerpo = cont[1:].strip()
            idx += 1
            if not cuerpo:
                if idx < len(lineas) and lineas[idx][0] > indent:
                    val, idx = _parse_bloque(idx, lineas[idx][0])
                    items.append(val)
                else:
                    items.append("")
                continue
            m_kv = (
                re.match(r'^([^:"\']+?):(?:\s+(.*)|$)', cuerpo)
                if not (cuerpo.startswith('"') or cuerpo.startswith("'") or "://" in cuerpo.split(" ", 1)[0])
                else None
            )
            if m_kv:
                k = m_kv.group(1).strip().strip('"').strip("'")
                v = (m_kv.group(2) or "").strip()
                obj: Dict[str, Any] = {}
                if v == "":
                    if idx < len(lineas) and lineas[idx][0] > indent + 1:
                        sub_val, idx = _parse_bloque(idx, lineas[idx][0])
                        obj[k] = sub_val
                    else:
                        obj[k] = ""
                else:
                    obj[k] = _parsear_escalar(v)
                if idx < len(lineas) and lineas[idx][0] > indent:
                    extra, idx = _parse_mapa(idx, lineas[idx][0])
                    obj.update(extra)
                items.append(obj)
            else:
                items.append(_parsear_escalar(cuerpo))
        return items, idx

    resultado, _ = _parse_mapa(0, 0)
    return resultado


def extraer_frontmatter(texto: str) -> Tuple[Dict[str, Any], str]:
    """Separa el bloque YAML frontmatter (`--- ... ---`) del cuerpo Markdown."""
    limpio = texto.lstrip("\ufeff")
    if not limpio.startswith("---"):
        return {}, limpio
    m = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", limpio, re.DOTALL)
    if not m:
        return {}, limpio
    meta = parsear_yaml_simple(m.group(1))
    cuerpo = limpio[m.end():]
    return meta, cuerpo


# --------------------------------------------------------------------------
# Helpers de extracción de encabezados, tablas y referencias
# --------------------------------------------------------------------------
def extraer_atributos_encabezado(texto: str) -> Tuple[str, List[str]]:
    """Extrae criterios de rúbrica desde `# Título {#C1 #C2}` o `{criterios="C1, C2"}`."""
    m = _RE_ATTRS.search(texto)
    if not m:
        return texto.strip(), []
    titulo_limpio = texto[: m.start()].strip()
    bloque = m.group(1)
    crits: List[str] = []
    for cm in re.finditer(r'criterios\s*=\s*["\']([^"\']+)["\']', bloque, re.I):
        crits.extend(re.split(r"[,\s]+", cm.group(1).strip()))
    for hm in re.finditer(r"#([A-Za-z0-9_]+)", bloque):
        crits.append(hm.group(1))
    return titulo_limpio, [c.upper() for c in crits if c]


def dividir_fila_tabla(linea: str) -> List[str]:
    limpia = linea.strip()
    if limpia.startswith("|"):
        limpia = limpia[1:]
    if limpia.endswith("|"):
        limpia = limpia[:-1]
    return [c.strip() for c in limpia.split("|")]


def _extraer_referencias_meta(meta: Dict[str, Any]) -> List[ReferenciaIR]:
    refs_raw = meta.get("referencias") or []
    if not isinstance(refs_raw, list):
        return []
    salida: List[ReferenciaIR] = []
    for item in refs_raw:
        if not isinstance(item, dict) or not item.get("clave"):
            continue
        autores_raw = item.get("autores") or item.get("autor") or ["Autor"]
        autores = [str(autores_raw)] if isinstance(autores_raw, str) else [str(a) for a in autores_raw]
        salida.append(
            ReferenciaIR(
                clave=str(item["clave"]),
                autores=autores,
                anio=str(item.get("anio", item.get("año", "s. f."))),
                titulo=str(item.get("titulo", "")),
                fuente=str(item.get("fuente", "")),
                url=str(item.get("url", "")),
                detalles=str(item.get("detalles", "")),
                tipo=str(item.get("tipo", "libro")),
                texto=str(item.get("texto", "")),
            )
        )
    return salida


# --------------------------------------------------------------------------
# Parser Markdown -> DocumentoIR
# --------------------------------------------------------------------------
def parsear_markdown(texto: str, *, ruta_origen: Optional[Path] = None) -> DocumentoIR:
    """Convierte un texto Markdown con frontmatter YAML en un `DocumentoIR` tipado."""
    meta, cuerpo = extraer_frontmatter(texto)
    referencias = _extraer_referencias_meta(meta)

    transv_raw = meta.get("transversales") or []
    if isinstance(transv_raw, str):
        transversales = [x.strip().upper() for x in re.split(r"[,\s]+", transv_raw) if x.strip()]
    elif isinstance(transv_raw, list):
        transversales = [str(x).strip().upper() for x in transv_raw if str(x).strip()]
    else:
        transversales = []

    criterios_ref: Optional[List[str]] = None
    if meta.get("criterios_referencias"):
        cr = meta["criterios_referencias"]
        criterios_ref = [str(x).upper() for x in cr] if isinstance(cr, list) else [str(cr).upper()]

    bloques: List[BloqueIR] = []
    lineas = cuerpo.splitlines()
    i = 0
    total = len(lineas)
    num_figura = 0

    while i < total:
        linea = lineas[i]
        stripped = linea.strip()

        if not stripped:
            i += 1
            continue

        if stripped in ("---", "***", "<!-- pagebreak -->", "\\newpage"):
            bloques.append(SaltoPaginaIR())
            i += 1
            continue

        m_cod = re.match(r"^(`{3,})(.*)$", stripped)
        if m_cod:
            valla_len = len(m_cod.group(1))
            lenguaje = m_cod.group(2).strip()
            bloque_cod: List[str] = []
            i += 1
            while i < total and not re.fullmatch(r"`{" + str(valla_len) + r",}", lineas[i].strip()):
                bloque_cod.append(lineas[i])
                i += 1
            if i < total:
                i += 1
            bloques.append(CodigoIR(codigo="\n".join(bloque_cod), lenguaje=lenguaje))
            continue

        if stripped.startswith("$$"):
            leyenda = ""
            m_linea = re.match(r"^\$\$(.+?)\$\$(?:\s*\{leyenda\s*=\s*[\"']([^\"']+)[\"']\})?\s*$", stripped)
            if m_linea:
                expr = m_linea.group(1).strip()
                leyenda = m_linea.group(2) or ""
                i += 1
            else:
                expr_lineas: List[str] = []
                resto_ini = stripped[2:].strip()
                if resto_ini:
                    expr_lineas.append(resto_ini)
                i += 1
                while i < total and not lineas[i].strip().startswith("$$"):
                    expr_lineas.append(lineas[i])
                    i += 1
                if i < total:
                    cierre = lineas[i].strip()
                    m_ley = re.search(r'\{leyenda\s*=\s*["\']([^"\']+)["\']\}', cierre)
                    if m_ley:
                        leyenda = m_ley.group(1)
                    i += 1
                expr = " ".join(x.strip() for x in expr_lineas if x.strip())
            if i < total:
                m_com = re.match(r"^<!--\s*leyenda:\s*(.+?)\s*-->$", lineas[i].strip(), re.I)
                if m_com:
                    leyenda = m_com.group(1).strip()
                    i += 1
            bloques.append(EcuacionIR(expresion=expr, leyenda=leyenda))
            continue

        m_h = _RE_HEADING.match(stripped)
        if m_h:
            nivel = len(m_h.group(1))
            titulo_txt, crits = extraer_atributos_encabezado(m_h.group(2))
            if nivel == 1 and rub.normalizar(titulo_txt) in _TITULOS_REF:
                if crits:
                    criterios_ref = crits
                i += 1
                continue
            bloques.append(EncabezadoIR(nivel=nivel, texto=titulo_txt, criterios=crits))
            i += 1
            continue

        if "|" in stripped and i + 1 < total and _RE_SEP_TABLA.match(lineas[i + 1]):
            encabezados = dividir_fila_tabla(stripped)
            i += 2
            filas: List[List[str]] = []
            while i < total and "|" in lineas[i] and lineas[i].strip():
                fila = dividir_fila_tabla(lineas[i])
                while len(fila) < len(encabezados):
                    fila.append("")
                filas.append(fila[: len(encabezados)])
                i += 1
            bloques.append(TablaIR(encabezados=encabezados, filas=filas))
            continue

        if stripped.startswith(">"):
            cita_lineas: List[str] = []
            while i < total and lineas[i].strip().startswith(">"):
                cita_lineas.append(lineas[i].strip().lstrip(">").strip())
                i += 1
            texto_cita = " ".join(cita_lineas)
            m_etq = re.match(r"^\*\*([^*]+?):\*\*\s*(.+)$", texto_cita)
            if m_etq:
                etq, cuerpo_etq = m_etq.group(1).strip(), m_etq.group(2).strip()
            else:
                etq, cuerpo_etq = "Nota", texto_cita
            bloques.append(CitaBloqueIR(etiqueta=etq, texto=cuerpo_etq))
            continue

        m_img = _RE_IMAGEN.match(stripped)
        if m_img:
            alt = m_img.group(1).strip()
            ruta_raw = m_img.group(2).strip()
            pie = (m_img.group(3) or alt).strip()
            num_figura += 1
            bloques.append(FiguraIR(ruta=ruta_raw, alt=alt, pie=pie, numero=num_figura))
            i += 1
            continue

        m_bul = _RE_LISTA_BULLET.match(linea)
        if m_bul:
            bloques.append(ListaItemIR(texto=m_bul.group(1).strip(), ordenado=False))
            i += 1
            continue

        m_num = _RE_LISTA_NUM.match(linea)
        if m_num:
            bloques.append(ListaItemIR(texto=m_num.group(2).strip(), ordenado=True, marcador=m_num.group(1)))
            i += 1
            continue

        if stripped.startswith("<!--"):
            while i < total and "-->" not in lineas[i]:
                i += 1
            if i < total:
                i += 1
            continue

        parr_lineas: List[str] = [stripped]
        i += 1
        while i < total:
            sig = lineas[i].strip()
            if (
                not sig
                or sig.startswith("#")
                or sig.startswith("```")
                or sig.startswith("$$")
                or sig.startswith(">")
                or sig.startswith("<!--")
                or sig in ("---", "***", "<!-- pagebreak -->", "\\newpage")
                or _RE_IMAGEN.match(sig)
                or _RE_LISTA_BULLET.match(lineas[i])
                or _RE_LISTA_NUM.match(lineas[i])
                or ("|" in sig and i + 1 < total and _RE_SEP_TABLA.match(lineas[i + 1]))
            ):
                break
            parr_lineas.append(sig)
            i += 1
        bloques.append(ParrafoIR(texto=" ".join(parr_lineas)))

    return DocumentoIR(
        meta=meta,
        bloques=bloques,
        referencias=referencias,
        transversales=transversales,
        criterios_referencias=criterios_ref,
        ruta_origen=ruta_origen,
    )


def normalizar_lista_str(valor: Any) -> List[str]:
    """Normaliza un escalar o lista YAML a una lista limpia de cadenas no vacías."""
    if valor is None:
        return []
    if isinstance(valor, str):
        return [x.strip() for x in re.split(r"[,;\n]+", valor) if x.strip()]
    if isinstance(valor, (list, tuple)):
        return [str(x).strip() for x in valor if str(x).strip()]
    txt = str(valor).strip()
    return [txt] if txt else []


def _escapar_bibtex(texto: str) -> str:
    """Escapa caracteres especiales de BibTeX (`%`, `&`, `#`) sin alterar texto sano."""
    return (
        texto.replace("\\", r"\textbackslash{}")
        .replace("%", r"\%")
        .replace("&", r"\&")
        .replace("#", r"\#")
    )


def generar_bibtex(referencias: List[ReferenciaIR]) -> str:
    """Genera un archivo BibTeX estándar compatible con LaTeX (natbib/biblatex) y Typst."""
    entradas: List[str] = []
    for ref in referencias:
        tipo_bib = {
            "articulo": "article",
            "capitulo": "incollection",
            "conferencia": "inproceedings",
            "libro": "book",
        }.get(ref.tipo.lower(), "misc")
        autores_bib = " and ".join(_escapar_bibtex(a) for a in ref.autores)
        lineas = [f"@{tipo_bib}{{{ref.clave},"]
        lineas.append(f"  author = {{{autores_bib}}},")
        if ref.titulo:
            lineas.append(f"  title = {{{{{_escapar_bibtex(ref.titulo)}}}}},")
        if ref.anio and ref.anio != "s. f.":
            lineas.append(f"  year = {{{_escapar_bibtex(ref.anio)}}},")
        if ref.fuente:
            campo_f = (
                "journal"
                if tipo_bib == "article"
                else ("booktitle" if tipo_bib in ("inproceedings", "incollection") else "publisher")
            )
            lineas.append(f"  {campo_f} = {{{_escapar_bibtex(ref.fuente)}}},")
        if ref.detalles:
            lineas.append(f"  note = {{{_escapar_bibtex(ref.detalles)}}},")
        if ref.url:
            if "doi.org/" in ref.url.lower():
                partes_doi = re.split(r"doi\.org/", ref.url, maxsplit=1, flags=re.IGNORECASE)
                if len(partes_doi) == 2 and partes_doi[1].strip():
                    lineas.append(f"  doi = {{{partes_doi[1].strip()}}},")
            lineas.append(f"  url = {{{ref.url}}},")
        lineas.append("}")
        entradas.append("\n".join(lineas))
    return "\n\n".join(entradas) + ("\n" if entradas else "")


def parsear_archivo_markdown(ruta_md: Union[str, Path]) -> DocumentoIR:
    """Lee un archivo `.md` desde disco y devuelve su `DocumentoIR`."""
    origen = Path(ruta_md).resolve()
    if not origen.is_file():
        raise FileNotFoundError(f"No existe el archivo Markdown: {origen}")
    return parsear_markdown(origen.read_text(encoding="utf-8"), ruta_origen=origen)
