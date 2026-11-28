# -*- coding: utf-8 -*-
"""Gestor bibliográfico multi-estilo desacoplado (APA 7, IEEE y Vancouver).

Extraído como módulo independiente para romper la dependencia circular entre
`apa_docx` y `formato_institucional`, y permitir su reutilización directa desde
cualquier motor documental o flujo declarativo.
"""
from __future__ import annotations

import re
import unicodedata

ESTILOS_CITACION = ("apa7", "ieee", "vancouver")


def normalizar_estilo_citacion(estilo: str) -> str:
    clave = (estilo or "apa7").strip().lower()
    if clave in ("apa", "apa7", "apa 7"):
        return "apa7"
    if clave in ("ieee", "vancouver"):
        return clave
    raise ValueError(f"Estilo de citación no soportado: {estilo!r}. Válidos: {', '.join(ESTILOS_CITACION)}")


def apellido_autor(autor: str) -> str:
    """'Ramos, J. A.' → 'Ramos'; 'Oracle' → 'Oracle'."""
    return autor.split(",")[0].strip()


def autor_ieee(autor: str) -> str:
    """'Ramos, J. A.' → 'J. A. Ramos'; 'Oracle' → 'Oracle'."""
    if "," not in autor:
        return autor.strip()
    apellido, iniciales = [p.strip() for p in autor.split(",", 1)]
    return f"{iniciales} {apellido}".strip() if iniciales else apellido


def autor_vancouver(autor: str) -> str:
    """'Ramos, J. A.' → 'Ramos JA'; 'Oracle' → 'Oracle'."""
    if "," not in autor:
        return autor.strip()
    apellido, iniciales = [p.strip() for p in autor.split(",", 1)]
    inics_limpias = "".join(ch for ch in iniciales if ch.isalpha()).upper()
    return f"{apellido} {inics_limpias}".strip() if inics_limpias else apellido


def clave_alfabetica(texto: str) -> tuple[str, str]:
    """Clave de ordenación alfabética APA 7 insensible a tildes y mayúsculas ('Álvarez' < 'Benítez' < 'Zapata')."""
    limpio = str(texto).lstrip("*").strip()
    sin_tildes = "".join(
        ch for ch in unicodedata.normalize("NFKD", limpio) if not unicodedata.combining(ch)
    ).lower()
    return (sin_tildes, limpio.lower())


def unir_autores(elementos: list[str], conector: str = "y") -> str:
    if len(elementos) == 1:
        return elementos[0]
    return ", ".join(elementos[:-1]) + f" {conector} " + elementos[-1]


class Bibliografia:
    """Gestor bibliográfico multi-estilo (APA 7, IEEE numérico y Vancouver).

        bib = Bibliografia()                    # APA 7 por defecto
        bib_ieee = Bibliografia(estilo="ieee")  # IEEE numérico [1]
        bib_van = Bibliografia(estilo="vancouver")  # Vancouver numérico (1)

        bib.agregar("ramos2024", ["Ramos, J.", "Pérez, A."], 2024,
                    "Bases de datos relacionales", "Alfaomega")
        bib.agregar("oracle2024", ["Oracle"], 2024, "MySQL 8.4 reference manual",
                    url="https://dev.mysql.com/doc/refman/8.4/en/")
        bib.agregar("lee2023", ["Lee, K."], 2023, "Indexing strategies",
                    "Journal of Databases", detalles="12(3), 45–60", tipo="articulo")

        bib.cita("ramos2024")            → '(Ramos y Pérez, 2024)' | '[1]' | '(1)'
        bib.cita("ramos2024", "p. 15")   → '(Ramos y Pérez, 2024, p. 15)' | '[1, p. 15]' | '(1, p. 15)'
        bib.cita_narrativa("lee2023")    → 'Lee (2023)' | 'Lee [2]' | 'Lee (2)'
        referencias(doc, bib)            → sección Referencias en página nueva

    tipo="articulo" o "capitulo" pone en cursiva la fuente (revista, libro);
    el resto pone en cursiva el título. Para casos especiales, `texto=` da la
    entrada completa (con *cursivas* entre asteriscos).
    """

    def __init__(self, estilo: str = "apa7"):
        self.estilo = normalizar_estilo_citacion(estilo)
        self._fuentes: dict[str, dict] = {}
        self._citadas: set[str] = set()
        self._orden_aparicion: list[str] = []

    @property
    def es_numerico(self) -> bool:
        return self.estilo in ("ieee", "vancouver")

    def numero(self, clave: str) -> int:
        """Devuelve el índice numérico (1-based) asignado por orden de aparición."""
        if clave not in self._orden_aparicion:
            self._fuente(clave)
        return self._orden_aparicion.index(clave) + 1

    def agregar(
        self,
        clave,
        autores,
        anio,
        titulo="",
        fuente="",
        *,
        url="",
        detalles="",
        tipo="libro",
        texto="",
    ):
        if clave in self._fuentes:
            raise ValueError(f"La referencia '{clave}' ya existe")
        if isinstance(autores, str):
            autores = [autores]
        if not autores:
            raise ValueError(f"'{clave}': hace falta al menos un autor (persona u organización)")
        self._fuentes[clave] = dict(
            autores=list(autores),
            anio=str(anio),
            titulo=titulo,
            fuente=fuente,
            url=url,
            detalles=detalles,
            tipo=tipo,
            texto=texto,
        )
        return clave

    def _fuente(self, clave):
        if clave not in self._fuentes:
            disponibles = ", ".join(sorted(self._fuentes)) or "ninguna"
            raise KeyError(f"No hay referencia '{clave}' (hay: {disponibles})")
        if clave not in self._citadas:
            self._citadas.add(clave)
            self._orden_aparicion.append(clave)
        return self._fuentes[clave]

    def _autores_cita(self, f):
        apellidos = [apellido_autor(a) for a in f["autores"]]
        if len(apellidos) >= 3:
            return f"{apellidos[0]} et al."
        return " y ".join(apellidos)

    def cita(self, *claves, pagina=""):
        """Cita en el texto según el estilo activo:
        - apa7: '(Ramos, 2024)' / '(Lee, 2023; Ramos, 2024)'
        - ieee: '[1]' / '[1], [2]' / '[1, p. 15]'
        - vancouver: '(1)' / '(1,2)' / '(1, p. 15)'
        Una segunda posición textual se toma como página: cita('x', 'p. 15').
        """
        lista_claves = list(claves)
        if len(lista_claves) == 2 and lista_claves[1] not in self._fuentes and not pagina:
            pagina = str(lista_claves[1])
            lista_claves = lista_claves[:1]

        if self.estilo == "ieee":
            nums = [self.numero(clave) for clave in lista_claves]
            if len(nums) == 1 and pagina:
                return f"[{nums[0]}, {pagina}]"
            return ", ".join(f"[{n}]" for n in nums)

        if self.estilo == "vancouver":
            nums = [self.numero(clave) for clave in lista_claves]
            cuerpo = ",".join(str(n) for n in nums)
            return f"({cuerpo}, {pagina})" if pagina else f"({cuerpo})"

        partes = []
        for clave in lista_claves:
            f = self._fuente(clave)
            partes.append(f"{self._autores_cita(f)}, {f['anio']}")
        partes.sort(key=clave_alfabetica)
        texto = "; ".join(partes)
        return f"({texto}, {pagina})" if pagina else f"({texto})"

    def cita_narrativa(self, clave, pagina=""):
        """Cita narrativa:
        - apa7: 'Ramos y Pérez (2024)'
        - ieee: 'Ramos y Pérez [1]'
        - vancouver: 'Ramos y Pérez (1)'
        """
        f = self._fuente(clave)
        if self.estilo == "ieee":
            n = self.numero(clave)
            suf = f", {pagina}" if pagina else ""
            return f"{self._autores_cita(f)} [{n}{suf}]"
        if self.estilo == "vancouver":
            n = self.numero(clave)
            suf = f", {pagina}" if pagina else ""
            return f"{self._autores_cita(f)} ({n}{suf})"
        sufijo = f", {pagina}" if pagina else ""
        return f"{self._autores_cita(f)} ({f['anio']}{sufijo})"

    def entrada(self, clave) -> str:
        f = self._fuentes[clave]
        if f.get("texto"):
            if self.estilo == "ieee" and not re.match(r"^\[\d+\]\s+", str(f["texto"]).strip()):
                return f"[{self.numero(clave)}] {f['texto']}"
            if self.estilo == "vancouver" and not re.match(r"^\d+\.\s+", str(f["texto"]).strip()):
                return f"{self.numero(clave)}. {f['texto']}"
            return str(f["texto"])

        if self.estilo == "ieee":
            n = self.numero(clave)
            autores = unir_autores([autor_ieee(a) for a in f["autores"]])
            es_art = f["tipo"] in ("articulo", "capitulo")
            partes = [f"[{n}] {autores},"]
            if f["titulo"]:
                partes.append(f'"{f["titulo"]},\"' if es_art else f"*{f['titulo']}*.")
            fuente = f["fuente"]
            if fuente and fuente not in f["autores"]:
                fuente_fmt = f"*{fuente}*" if es_art else fuente
                bloque_f = f"{fuente_fmt}, {f['detalles']}" if f["detalles"] else fuente_fmt
                partes.append(f"{bloque_f}, {f['anio']}.")
            elif f["detalles"]:
                partes.append(f"{f['detalles']}, {f['anio']}.")
            else:
                partes.append(f"{f['anio']}.")
            if f["url"]:
                partes.append(f"Disponible en: {f['url']}")
            return " ".join(partes)

        if self.estilo == "vancouver":
            n = self.numero(clave)
            autores = ", ".join(autor_vancouver(a) for a in f["autores"])
            if not autores.endswith("."):
                autores += "."
            partes = [f"{n}. {autores}"]
            if f["titulo"]:
                partes.append(f"{f['titulo'].rstrip('.')}.")
            fuente = f["fuente"]
            if fuente and fuente not in f["autores"]:
                fuente_txt = f"{fuente.rstrip('.')}."
                anio_det = f"{f['anio']};{f['detalles'].rstrip('.')}." if f["detalles"] else f"{f['anio']}."
                partes.append(f"{fuente_txt} {anio_det}")
            elif f["detalles"]:
                partes.append(f"{f['anio']};{f['detalles'].rstrip('.')}.")
            else:
                partes.append(f"{f['anio']}.")
            if f["url"]:
                partes.append(f"Disponible en: {f['url']}")
            return " ".join(partes)

        autores = unir_autores(f["autores"])
        if not autores.endswith("."):
            autores += "."
        partes = [f"{autores} ({f['anio']})."]
        cursiva_fuente = f["tipo"] in ("articulo", "capitulo")
        if f["titulo"]:
            tit_limpio = str(f["titulo"]).rstrip(".")
            partes.append(f"{tit_limpio}." if cursiva_fuente else f"*{tit_limpio}*.")
        fuente = f["fuente"]
        detalles = str(f["detalles"]).rstrip(".")
        if fuente and fuente not in f["autores"]:
            fuente_fmt = f"*{fuente}*" if cursiva_fuente else fuente
            partes.append(f"{fuente_fmt}, {detalles}." if detalles else f"{fuente_fmt.rstrip('.')}.")
        elif detalles:
            partes.append(f"{detalles}.")
        if f["url"]:
            partes.append(f["url"])
        return " ".join(partes)

    def no_citadas(self):
        return sorted(set(self._fuentes) - self._citadas)

    def ordenadas(self):
        if self.es_numerico:
            return list(self._orden_aparicion)

        def orden(clave):
            f = self._fuentes[clave]
            return ([clave_alfabetica(apellido_autor(a)) for a in f["autores"]], f["anio"])

        return sorted(self._citadas, key=orden)
