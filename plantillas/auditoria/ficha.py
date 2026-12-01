# -*- coding: utf-8 -*-
"""Lectura y escritura de las fichas en Markdown: TAREA.md y el README.md de
cada materia.

Las fichas son texto libre para personas, así que el análisis es tolerante:
los comentarios HTML (<!-- ... -->) cuentan como campos vacíos y los campos
que no aparecen se devuelven como None.
"""
import datetime
import re
import warnings
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PALABRAS_POR_PAGINA = 275  # Times New Roman 12 a doble espacio, aproximado

_COMENTARIO = re.compile(r"<!--.*?-->", re.S)
_CAMPO = re.compile(r"^\s*-\s*\*\*(?P<campo>[^*]+?):\*\*\s*(?P<valor>.*)$")


def sin_comentarios(texto: str) -> str:
    return _COMENTARIO.sub("", texto).strip()


# --------------------------------------------------------------------------
# Markdown mínimo: secciones, campos y tablas
# --------------------------------------------------------------------------
def seccion(texto: str, nombre: str) -> tuple[int, int] | None:
    """Rango [inicio, fin) de las líneas bajo '## <nombre>' (sin el título)."""
    lineas = texto.splitlines()
    inicio = None
    for i, linea in enumerate(lineas):
        if re.match(r"^##\s+", linea):
            if inicio is not None:
                return inicio, i
            if linea[2:].strip().lower() == nombre.lower():
                inicio = i + 1
    return (inicio, len(lineas)) if inicio is not None else None


def campos(texto: str) -> dict:
    """Campos '- **Clave:** valor' → {'clave': 'valor'} (claves en minúsculas).

    Soporta valores en la misma línea y sub-viñetas o líneas indentadas
    subordinadas (p. ej. listas de integrantes).
    """
    valores = {}
    clave_actual = None
    lineas_acumuladas: list[str] = []

    for linea in texto.splitlines():
        m = _CAMPO.match(linea)
        if m:
            if clave_actual is not None:
                valores[clave_actual] = sin_comentarios("\n".join(lineas_acumuladas).strip())
            clave_actual = m["campo"].strip().lower()
            val = m["valor"].strip()
            lineas_acumuladas = [val] if val else []
        elif clave_actual is not None:
            stripped = linea.strip()
            if (linea.startswith((" ", "\t")) or stripped.startswith(("-", "*", "•"))) and not linea.startswith("#") and stripped:
                lineas_acumuladas.append(stripped)
            elif not stripped:
                continue
            else:
                valores[clave_actual] = sin_comentarios("\n".join(lineas_acumuladas).strip())
                clave_actual = None
                lineas_acumuladas = []

    if clave_actual is not None:
        valores[clave_actual] = sin_comentarios("\n".join(lineas_acumuladas).strip())

    return valores


def reemplazar_campo(texto: str, campo: str, valor: str) -> str:
    patron = re.compile(r"^(\s*-\s*\*\*" + re.escape(campo) + r":\*\*\s*).*$", re.M | re.I)
    if not patron.search(texto):
        raise KeyError(f"no hay un campo '{campo}'")
    return patron.sub(lambda m: m[1] + valor, texto, count=1)


def celdas(linea: str) -> list[str]:
    """'| a | b \\| c |' → ['a', 'b | c']."""
    interior = linea.strip()
    interior = interior[1:] if interior.startswith("|") else interior
    interior = interior[:-1] if interior.endswith("|") and not interior.endswith("\\|") else interior
    partes = re.split(r"(?<!\\)\|", interior)
    return [p.strip().replace("\\|", "|") for p in partes]


def es_separador(linea: str) -> bool:
    return bool(re.fullmatch(r"\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*", linea))


def tablas(lineas: list[str], desde: int = 0, hasta: int | None = None):
    """Devuelve las tablas como (inicio, fin, encabezados, filas)."""
    hasta = len(lineas) if hasta is None else hasta
    i = desde
    while i < hasta:
        if lineas[i].lstrip().startswith("|") and i + 1 < hasta and es_separador(lineas[i + 1]):
            inicio = i
            encabezados = celdas(lineas[i])
            filas = []
            i += 2
            while i < hasta and lineas[i].lstrip().startswith("|"):
                filas.append(celdas(lineas[i]))
                i += 1
            yield inicio, i, encabezados, filas
        else:
            i += 1


def escapar_celda(texto) -> str:
    return str(texto).replace("|", "\\|").replace("\n", " ")


# --------------------------------------------------------------------------
# Valores de los campos
# --------------------------------------------------------------------------
def leer_fecha(texto: str | None) -> datetime.date | None:
    """Acepta AAAA-MM-DD y DD/MM/AAAA."""
    if not texto:
        return None
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto)
    if m:
        a, mes, d = map(int, m.groups())
    else:
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto)
        if not m:
            return None
        d, mes, a = map(int, m.groups())
    try:
        return datetime.date(a, mes, d)
    except ValueError:
        return None


def leer_extension(texto: str | None) -> int | None:
    """'1500 palabras' → 1500; '4-6 páginas' → 5 × PALABRAS_POR_PAGINA."""
    if not texto:
        return None
    numeros = [int(n) for n in re.findall(r"\d+", texto.replace(".", ""))]
    if not numeros:
        return None
    media = sum(numeros) / len(numeros)
    if re.search(r"p[áa]g", texto, re.I):
        media *= PALABRAS_POR_PAGINA
    return int(round(media))


# --------------------------------------------------------------------------
# Fichas
# --------------------------------------------------------------------------
@dataclass
class Materia:
    carpeta: Path
    nombre: str
    docente: str | None = None
    formato: str | None = None


@dataclass
class Tarea:
    carpeta: Path
    codigo: str
    titulo: str
    materia: Materia
    estado: str = "pendiente"
    fecha: datetime.date | None = None
    extension: int | None = None
    formato: str | None = None
    campos: dict = field(default_factory=dict)
    modalidad: str = "individual"
    grupo: str | None = None
    integrantes: list[str] = field(default_factory=list)
    grupo_excluido: bool = False

    @property
    def es_grupal(self) -> bool:
        return (
            self.modalidad.lower() == "grupal"
            or bool(self.grupo)
            or len(self.integrantes) > 1
        )

    def resolver_integrantes(self, config_dict: dict | None = None) -> list[str]:
        """Devuelve los integrantes de la tarea, con fallback a .env o estudiante único."""
        if self.integrantes:
            return list(self.integrantes)
        if config_dict:
            if self.es_grupal and config_dict.get("INTEGRANTES_DEFECTO"):
                raw = config_dict["INTEGRANTES_DEFECTO"]
                return [i.strip() for i in raw.split(",") if i.strip()]
            if config_dict.get("NOMBRE_ESTUDIANTE"):
                return [config_dict["NOMBRE_ESTUDIANTE"]]
        return []

    @property
    def ruta(self) -> Path:
        return self.carpeta / "TAREA.md"

    @property
    def base(self) -> str:
        return self.carpeta.name


def ruta_ficha_materia(carpeta: Path) -> Path:
    """Localiza la ficha técnica de la materia (prioriza MATERIA.md, con fallback a README.md)."""
    materia_md = Path(carpeta) / "MATERIA.md"
    if materia_md.exists():
        return materia_md
    readme_md = Path(carpeta) / "README.md"
    if readme_md.exists():
        return readme_md
    return materia_md


def leer_materia(carpeta: Path) -> Materia:
    carpeta = Path(carpeta)
    ficha = ruta_ficha_materia(carpeta)
    if not ficha.exists():
        return Materia(carpeta, carpeta.name)
    texto = ficha.read_text(encoding="utf-8")
    nombre = next((linea[2:].strip() for linea in texto.splitlines() if linea.startswith("# ")), carpeta.name)
    datos = {}
    for _, _, _, filas in tablas(texto.splitlines()):
        for fila in filas:
            if len(fila) >= 2:
                datos[fila[0].strip("* ").lower()] = sin_comentarios(fila[1]) or None
    return Materia(carpeta, nombre, datos.get("docente"), datos.get("formato que pide el docente"))


def leer_tarea(carpeta: Path) -> Tarea:
    carpeta = Path(carpeta).resolve()
    ruta = carpeta / "TAREA.md"
    if not ruta.exists():
        raise FileNotFoundError(f"No existe {ruta}")
    texto = ruta.read_text(encoding="utf-8")
    primera = next((linea[2:].strip() for linea in texto.splitlines() if linea.startswith("# ")), carpeta.name)

    codigo, _, titulo = primera.partition(" — ")
    datos = campos(texto)
    rango = seccion(texto, "Formato")
    formato_seccion = sin_comentarios("\n".join(texto.splitlines()[slice(*rango)])) if rango else ""
    formato = formato_seccion or datos.get("formato") or None

    # Extracción y normalización de modalidad y equipo
    grupo = datos.get("grupo") or None
    grupo_excluido = False
    if grupo and es_grupo_excluido(grupo):
        grupo = None
        grupo_excluido = True

    integrantes_raw = datos.get("integrantes") or datos.get("autor") or datos.get("estudiante") or ""
    integrantes = [
        re.sub(r"^[-*•\d.]+\s*", "", item).strip()
        for item in re.split(r"[,;\n]+", integrantes_raw)
        if re.sub(r"^[-*•\d.]+\s*", "", item).strip()
    ]

    mod_campo = datos.get("modalidad")
    if mod_campo is not None:
        es_grupal = mod_campo.strip().lower() in ("grupal", "grupo", "en equipo", "equipo")
    else:
        es_grupal = bool(grupo) or len(integrantes) > 1
    modalidad = "grupal" if es_grupal else "individual"

    return Tarea(
        carpeta=carpeta,
        codigo=codigo.strip() or carpeta.name.split("_")[0],
        titulo=titulo.strip() or primera,
        materia=leer_materia(carpeta.parent),
        estado=(datos.get("estado") or "pendiente").lower(),
        fecha=leer_fecha(datos.get("fecha de entrega")),
        extension=leer_extension(datos.get("extensión") or datos.get("extension")),
        formato=formato or None,
        campos=datos,
        modalidad=modalidad,
        grupo=grupo,
        integrantes=integrantes,
        grupo_excluido=grupo_excluido,
    )


def leer_tarea_opcional(carpeta: Path | str | None) -> Tarea | None:
    """Lee `TAREA.md` si existe en `carpeta`.

    Si el archivo no existe devuelve `None` sin ruido; si existe pero falla al
    leerse o parsearse, emite `RuntimeWarning` para evitar degradación silenciosa
    de modalidad/grupo/integrantes.
    """
    if carpeta is None:
        return None
    ruta_carpeta = Path(carpeta)
    if not (ruta_carpeta / "TAREA.md").is_file():
        return None
    try:
        return leer_tarea(ruta_carpeta)
    except Exception as exc:
        warnings.warn(
            f"No se pudo leer TAREA.md en '{ruta_carpeta}': {exc}",
            RuntimeWarning,
            stacklevel=2,
        )
        return None


_VALORES_GRUPO_EXCLUIDO = (
    "n/a",
    "na",
    "ninguno",
    "ninguna",
    "-",
    "no aplica",
    "none",
)


def es_grupo_excluido(valor: str | None) -> bool:
    """Devuelve True si el texto indica exclusión explícita de nombre de grupo (p. ej. `N/A`)."""
    if valor is None:
        return False
    return str(valor).strip().lower() in _VALORES_GRUPO_EXCLUIDO


def normalizar_autoria(
    modalidad: str | None = None,
    grupo: str | None = None,
    integrantes: str | list[str] | tuple[str, ...] | None = None,
    cfg: dict[str, str] | None = None,
    *,
    nombre: str | None = None,
    defecto_autor: str = "Autor",
    grupo_excluido: bool = False,
) -> tuple[bool, str | None, list[str]]:
    """Normaliza modalidad, grupo e integrantes en un único lugar para todos los motores.

    Devuelve `(es_grupal, grupo_limpio, lista_integrantes)`.
    """
    cfg_actual = cfg or {}
    excluido = bool(grupo_excluido)
    grupo_limpio = str(grupo).strip() if grupo is not None else None
    if grupo_limpio == "":
        grupo_limpio = None
    if grupo_limpio and es_grupo_excluido(grupo_limpio):
        grupo_limpio = None
        excluido = True

    lista: list[str] = []
    if isinstance(integrantes, str):
        lista = [i.strip() for i in re.split(r"[,;\n]+", integrantes) if i.strip()]
    elif isinstance(integrantes, (list, tuple)):
        lista = [str(i).strip() for i in integrantes if str(i).strip()]

    mod_str = (str(modalidad) if modalidad is not None else "").strip().lower()
    if mod_str in ("individual", "solo", "unipersonal"):
        es_grupal = False
    elif mod_str in ("grupal", "grupo", "en equipo", "equipo"):
        es_grupal = True
    else:
        es_grupal = bool(grupo_limpio) or len(lista) > 1

    if not es_grupal:
        grupo_limpio = None
    elif not grupo_limpio and not excluido:
        grupo_def = str(cfg_actual.get("GRUPO_DEFECTO") or "").strip()
        if grupo_def:
            grupo_limpio = grupo_def

    if not lista:
        if es_grupal and cfg_actual.get("INTEGRANTES_DEFECTO"):
            lista = [i.strip() for i in cfg_actual["INTEGRANTES_DEFECTO"].split(",") if i.strip()]
        elif nombre:
            lista = [nombre]
        elif cfg_actual.get("NOMBRE_ESTUDIANTE"):
            nom_env = cfg_actual["NOMBRE_ESTUDIANTE"]
            if es_grupal and "," in nom_env:
                lista = [i.strip() for i in nom_env.split(",") if i.strip()]
            else:
                lista = [nom_env]
        else:
            lista = [defecto_autor]

    return es_grupal, grupo_limpio, lista


@dataclass(frozen=True)
class MetadatosEditorial:
    """Metadatos normalizados de autoría y contexto editorial para cualquier backend."""

    es_grupal: bool
    grupo: str | None
    autores: list[str]
    institucion: str = ""
    carrera: str = ""
    docente: str = ""
    subtitulo: str = ""
    fecha: str = ""

    @property
    def linea_autores(self) -> str:
        """Formatea la línea compacta de autor(es) para cabeceras tipo paper/IEEE."""
        base = ", ".join(self.autores if self.es_grupal else self.autores[:1])
        if self.es_grupal and self.grupo:
            return f"{base} ({self.grupo})"
        return base

    @property
    def lineas_portada_autoria(self) -> list[str]:
        """Devuelve las líneas de autoría para portadas APA 7 (grupo + integrantes o autor único)."""
        if self.es_grupal:
            lineas: list[str] = []
            if self.grupo:
                lineas.append(self.grupo)
            lineas.extend(self.autores)
            return lineas
        return self.autores[:1]


def resolver_metadatos_ir(
    meta: Mapping[str, Any],
    *,
    tarea: Path | str | None = None,
    ruta_origen: Path | None = None,
    cfg: dict[str, str] | None = None,
) -> MetadatosEditorial:
    """Resuelve autoría y metadatos editoriales combinando YAML > TAREA.md > .env."""
    carpeta_tarea: Path | None = None
    if tarea is not None:
        carpeta_tarea = Path(tarea)
    elif ruta_origen is not None and (ruta_origen.parent / "TAREA.md").is_file():
        carpeta_tarea = ruta_origen.parent

    t_obj = leer_tarea_opcional(carpeta_tarea)

    if cfg is not None:
        cfg_actual = dict(cfg)
    else:
        if __package__ in (None, "") or "." not in __package__:
            from nucleo import config as _cfg_mod  # type: ignore[import-not-found]
        else:
            from ..nucleo import config as _cfg_mod
        try:
            cfg_actual = dict(_cfg_mod.cargar())
        except _cfg_mod.ConfigError:
            cfg_actual = {}

    modalidad_raw = meta.get("modalidad")
    if modalidad_raw is None and t_obj is not None:
        modalidad_raw = t_obj.modalidad

    grupo_meta = meta.get("grupo")
    grupo_meta_str = str(grupo_meta).strip() if grupo_meta is not None else ""
    if grupo_meta_str:
        grupo_raw: str | None = grupo_meta_str
        grupo_excluido_flag = es_grupo_excluido(grupo_meta_str)
    elif t_obj is not None:
        grupo_raw = t_obj.grupo
        grupo_excluido_flag = t_obj.grupo_excluido
    else:
        grupo_raw = None
        grupo_excluido_flag = False

    integrantes_raw = meta.get("integrantes") or meta.get("autor") or meta.get("estudiante")
    if not integrantes_raw and t_obj is not None and t_obj.integrantes:
        integrantes_raw = t_obj.integrantes

    es_grupal, grupo, autores = normalizar_autoria(
        modalidad=str(modalidad_raw) if modalidad_raw is not None else None,
        grupo=grupo_raw,
        integrantes=integrantes_raw,
        cfg=cfg_actual,
        defecto_autor="Autor",
        grupo_excluido=grupo_excluido_flag,
    )

    institucion = str(meta.get("institucion") or cfg_actual.get("INSTITUCION") or "").strip()
    carrera = str(meta.get("carrera") or meta.get("organizacion") or cfg_actual.get("CARRERA") or "").strip()
    docente = str(
        meta.get("docente")
        or (t_obj.materia.docente if t_obj is not None and t_obj.materia.docente else "")
        or ""
    ).strip()
    subtitulo = str(
        meta.get("materia")
        or meta.get("subtitulo")
        or (t_obj.materia.nombre if t_obj is not None and t_obj.materia.nombre else "")
        or ""
    ).strip()
    fecha = str(
        meta.get("fecha")
        or meta.get("periodo")
        or (t_obj.fecha.isoformat() if t_obj is not None and t_obj.fecha else "")
        or ""
    ).strip()

    return MetadatosEditorial(
        es_grupal=es_grupal,
        grupo=grupo,
        autores=autores,
        institucion=institucion,
        carrera=carrera,
        docente=docente,
        subtitulo=subtitulo,
        fecha=fecha,
    )


def marcar_estado(tarea: Tarea, estado: str) -> list[Path]:
    """Cambia 'Estado:' en TAREA.md y la fila de la tabla de la ficha de materia."""
    cambiados = []
    texto = tarea.ruta.read_text(encoding="utf-8")
    tarea.ruta.write_text(reemplazar_campo(texto, "Estado", estado), encoding="utf-8")
    cambiados.append(tarea.ruta)

    ficha = ruta_ficha_materia(tarea.materia.carpeta)
    if ficha.exists():
        lineas = ficha.read_text(encoding="utf-8").splitlines()
        for i, linea in enumerate(lineas):
            fila = celdas(linea) if linea.lstrip().startswith("|") else []
            if len(fila) >= 3 and fila[0].strip("`") == tarea.base:
                fila[-1] = estado
                lineas[i] = "| " + " | ".join(escapar_celda(c) for c in fila) + " |"
                ficha.write_text("\n".join(lineas) + "\n", encoding="utf-8")
                cambiados.append(ficha)
                break
    return cambiados
