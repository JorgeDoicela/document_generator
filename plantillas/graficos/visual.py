# -*- coding: utf-8 -*-
"""Módulo de componentes visuales de alta fidelidad para tareas académicas.

Proporciona renderizado de capturas de terminal (CLI), bloques de código
estilizados para WordML y diagramas técnicos con soporte dual e instantáneo
para temas Dark (Modern) y Light (Academic Paper).
"""
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from PIL import Image, ImageDraw, ImageFont

if __package__ in (None, "") or "." not in __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from nucleo import plataforma  # type: ignore[import-not-found]
    from wordml.tablas_docx import (  # type: ignore[import-not-found]  # noqa: F401
        EstilosTabla,
        Temas,
        _calcular_anchos_proporcionales,
        _fijar_ancho_celda_xml,
        agregar_texto_enriquecido_celda,
        bloque_codigo_word,
        resolver_estilo_tabla,
        set_borde_celda_especifico,
        sombrear_celda_word,
        tabla_estilizada,
    )
else:
    from ..nucleo import plataforma
    from ..wordml.tablas_docx import (  # noqa: F401
        EstilosTabla,
        Temas,
        _calcular_anchos_proporcionales,
        _fijar_ancho_celda_xml,
        agregar_texto_enriquecido_celda,
        bloque_codigo_word,
        resolver_estilo_tabla,
        set_borde_celda_especifico,
        sombrear_celda_word,
        tabla_estilizada,
    )


# ==============================================================================
# 1. PALETAS Y DEFINICIÓN DE TEMAS VISUALES
# ==============================================================================
REGLAS_RESALTADO_DEFECTO: Dict[str, Tuple[str, ...]] = {
    "texto_exito": ("ÉXITO", "exitosamente", "OK", "PASSED", "SUCCESS", "APROBADO", "ACCESO CONCEDIDO"),
    "texto_alerta": ("Error", "ERROR", "FAIL", "FAILED", "DENEGADO", "BLOQUEADO", "Fallido", "REPROBADO"),
    "texto_clave": ("WARN", "WARNING", "AVISO", "INFO", "Total", "Promedio", "Resultado"),
}


PALETAS_TERMINAL: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    Temas.DARK: {
        "fondo_tarjeta": (26, 27, 38),       # Tokyo Night / Dark Slate
        "fondo_cabecera": (36, 40, 59),      # Barra superior
        "borde_ventana": (65, 72, 104),      # Borde sutil
        "texto_titulo": (169, 177, 214),     # Título de ventana
        "prompt_host": (122, 162, 247),      # Azul prompt
        "prompt_cmd": (192, 202, 245),       # Comando
        "texto_general": (169, 177, 214),    # Texto normal
        "texto_separador": (65, 72, 104),    # Líneas divisorias
        "texto_banner": (187, 154, 247),     # Púrpura banners
        "texto_entrada": (158, 206, 106),    # Verde entrada usuario
        "texto_exito": (115, 218, 202),      # Turquesa éxito
        "texto_alerta": (247, 118, 142),     # Rojo suave alerta/error
        "texto_clave": (224, 175, 104),      # Naranja variables
        "boton_cerrar": (247, 118, 142),
        "boton_minimizar": (224, 175, 104),
        "boton_maximizar": (158, 206, 106),
    },
    Temas.LIGHT: {
        "fondo_tarjeta": (248, 250, 252),    # Slate 50 (Gris perla)
        "fondo_cabecera": (241, 245, 249),   # Slate 100
        "borde_ventana": (203, 213, 225),    # Slate 300
        "texto_titulo": (71, 85, 105),       # Slate 600
        "prompt_host": (2, 132, 199),        # Sky 600
        "prompt_cmd": (15, 23, 42),          # Slate 900
        "texto_general": (51, 65, 85),       # Slate 700
        "texto_separador": (148, 163, 184),  # Slate 400
        "texto_banner": (124, 58, 237),      # Violet 600
        "texto_entrada": (22, 101, 52),      # Emerald 800
        "texto_exito": (13, 148, 136),       # Teal 600
        "texto_alerta": (225, 29, 72),       # Rose 600
        "texto_clave": (194, 65, 12),        # Amber 700
        "boton_cerrar": (244, 63, 94),
        "boton_minimizar": (245, 158, 11),
        "boton_maximizar": (16, 185, 129),
    },
}


# ==============================================================================
# 2. SANITIZACIÓN ROBUSTA DE SALIDAS (MOJIBAKE Y SECUENCIAS ANSI)
# ==============================================================================
def sanitizar_salida_terminal(raw: Union[bytes, str]) -> List[str]:
    """Limpia mojibake de PSeInt/Linux y erradica secuencias de escape ANSI.

    Resuelve la mezcla histórica donde ejecutables en C (como PSeInt CLI)
    imprimen banners en Latin-1 (0xf3 para 'ó') y el cuerpo en UTF-8.
    """
    if isinstance(raw, bytes):
        # Sustitución de bytes de control y banderas aisladas Latin-1
        b_corregido = raw.replace(b"Ejecuci\xf3n", "Ejecución".encode("utf-8"))
        try:
            texto = b_corregido.decode("utf-8")
        except UnicodeDecodeError:
            try:
                texto = b_corregido.decode("latin-1")
            except Exception:
                texto = b_corregido.decode("utf-8", errors="replace")
    else:
        texto = raw

    # Erradicar secuencias de control ANSI (cursor, colores VT100, clears)
    texto = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", texto)
    texto = re.sub(r"\[\?25[hl]", "", texto)  # Secuencias residuales [?25h
    texto = re.sub(r"\[[0-9]+;[0-9]+[Hf]", "", texto)

    # Subsanar dobles decodificaciones (mojibake común en terminales)
    reparaciones = {
        "AUTENTICACIÃ N": "AUTENTICACIÓN",
        "AutenticaciÃ³n": "Autenticación",
        "AutenticaciÃ n": "Autenticación",
        "contraseÃ±a": "contraseña",
        "ContraseÃ±a": "Contraseña",
        "Ã XITO": "ÉXITO",
        "Ã‰XITO": "ÉXITO",
        "EjecuciÃ³n": "Ejecución",
        "número": "número",
        "nÃºmero": "número",
    }
    for err, fix in reparaciones.items():
        texto = texto.replace(err, fix)

    lineas = [linea.rstrip("\r\n") for linea in texto.splitlines()]
    # Filtrar avisos de compilación previos no relevantes para la captura de ejecución
    return [linea for linea in lineas if "Leyendo archivo y comprobando sintaxis" not in linea]


# ==============================================================================
# 3. RENDERIZADOR DE TERMINAL MULTI-TEMA (ALTA RESOLUCIÓN RETINA 2X)
# ==============================================================================
def renderizar_terminal(
    titulo_ventana: str,
    comando_mostrado: str,
    salida_lineas: Union[List[str], str, bytes],
    ruta_salida: Union[Path, str],
    *,
    tema: str = Temas.DARK,
    prompt_user: str = "user@workstation:~$ ",
    ancho_logico: int = 900,
    fuente_path: Optional[Path] = None,
    reglas_resaltado: Optional[Dict[str, Tuple[str, ...]]] = None,
) -> Path:
    """Renderiza una captura de consola de alta fidelidad estética.

    Genera a escala 2x con filtro Lanczos para garantizar nitidez tipográfica
    absoluta (antialiasing vectorial) en el documento PDF final.
    """
    if isinstance(salida_lineas, (bytes, str)):
        lineas_procesadas = sanitizar_salida_terminal(salida_lineas)
    else:
        lineas_procesadas = [
            linea for raw_l in salida_lineas for linea in sanitizar_salida_terminal(raw_l)
        ]

    # Normalización del tema (soporte para dark y light)
    modo = Temas.LIGHT if str(tema).lower() in ("light", "claro", "blanco") else Temas.DARK
    paleta = PALETAS_TERMINAL[modo]

    fpath = plataforma.resolver_fuente_monospace(
        fuente_explicita=Path(fuente_path) if fuente_path else None,
    )

    scale = 2  # Super-sampling 2x
    font_size = 14 * scale
    font = ImageFont.truetype(str(fpath), font_size) if fpath else ImageFont.load_default()
    title_font = ImageFont.truetype(str(fpath), 12 * scale) if fpath else font

    header_h = 38 * scale
    line_h = 24 * scale
    pad_x = 24 * scale
    pad_y = 18 * scale

    ancho_px = ancho_logico * scale
    total_lineas = len(lineas_procesadas) + 2  # prompt + espacio + salida
    alto_px = header_h + (total_lineas * line_h) + (pad_y * 2)

    # Lienzo con transparencia para bordes redondeados limpios
    img = Image.new("RGBA", (ancho_px, alto_px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    radius = 10 * scale

    # Tarjeta redondeada principal
    draw.rounded_rectangle(
        [(0, 0), (ancho_px - 1, alto_px - 1)],
        radius=radius,
        fill=paleta["fondo_tarjeta"],
        outline=paleta["borde_ventana"],
        width=1 * scale,
    )

    # Cabecera redondeada en la parte superior
    draw.rounded_rectangle(
        [(0, 0), (ancho_px - 1, header_h + radius)],
        radius=radius,
        fill=paleta["fondo_cabecera"],
    )
    # Rellenar la unión para que solo la parte superior sea redondeada
    draw.rectangle([(0, header_h), (ancho_px - 1, header_h + radius)], fill=paleta["fondo_tarjeta"])
    draw.line([(0, header_h), (ancho_px - 1, header_h)], fill=paleta["borde_ventana"], width=1 * scale)

    # Botones estilo macOS / GNOME
    btn_r = 5 * scale
    btn_y = header_h // 2
    botones = [
        (18 * scale, paleta["boton_cerrar"]),
        (34 * scale, paleta["boton_minimizar"]),
        (50 * scale, paleta["boton_maximizar"]),
    ]
    for bx, bcol in botones:
        draw.ellipse([(bx - btn_r, btn_y - btn_r), (bx + btn_r, btn_y + btn_r)], fill=bcol)

    # Título centrado en la barra de título
    bbox = draw.textbbox((0, 0), titulo_ventana, font=title_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(
        ((ancho_px - tw) // 2, (header_h - th) // 2),
        titulo_ventana,
        fill=paleta["texto_titulo"],
        font=title_font,
    )

    # Renderizado del prompt inicial
    curr_y = header_h + pad_y
    draw.text((pad_x, curr_y), prompt_user, fill=paleta["prompt_host"], font=font)
    pb = draw.textbbox((0, 0), prompt_user, font=font)
    pw = pb[2] - pb[0]
    draw.text((pad_x + pw, curr_y), comando_mostrado, fill=paleta["prompt_cmd"], font=font)
    curr_y += line_h + (4 * scale)

    # Renderizado inteligente con resaltado sintáctico configurable
    reglas = reglas_resaltado if reglas_resaltado is not None else REGLAS_RESALTADO_DEFECTO
    for linea in lineas_procesadas:
        linea_str = linea.rstrip()
        col = paleta["texto_general"]

        if "***" in linea_str:
            col = paleta["texto_banner"]
        elif "===" in linea_str or "---" in linea_str:
            col = paleta["texto_separador"]
        elif linea_str.startswith(">"):
            col = paleta["texto_entrada"]
        elif any(w in linea_str for w in reglas.get("texto_exito", ())):
            col = paleta["texto_exito"]
        elif any(w in linea_str for w in reglas.get("texto_alerta", ())):
            col = paleta["texto_alerta"]
        elif any(w in linea_str for w in reglas.get("texto_clave", ())):
            col = paleta["texto_clave"]

        draw.text((pad_x, curr_y), linea_str, fill=col, font=font)
        curr_y += line_h

    # Redimensionado con filtro Lanczos para antialiasing de alta calidad
    out_img = img.resize((ancho_px // scale, alto_px // scale), Image.Resampling.LANCZOS)

    salida_path = Path(ruta_salida).resolve()
    salida_path.parent.mkdir(parents=True, exist_ok=True)
    out_img.save(str(salida_path), "PNG", optimize=True)
    return salida_path


# ==============================================================================
# 4. MOTOR VECTORIAL DE DIAGRAMAS DE MARCOS (FRAMES) Y REDES DEL CONOCIMIENTO
# ==============================================================================
def renderizar_diagrama_marco_formal(
    nombre_marco: str,
    slots_data: List[Tuple[Any, ...]],
    ruta_salida: Union[Path, str],
    *,
    titulo_grafica: Optional[str] = None,
    ancho_pulgadas: float = 10.0,
    alto_pulgadas: float = 7.4,
    dpi: int = 300,
) -> Path:
    """Renderiza un diagrama visual de marco (Frame) formal con prevención absoluta de desbordamiento.

    Cada ranura (slot) se estructura en dos sub-filas defensivas:
      - Fila 1: Nombre de ranura (izq) y Tipo de dato (der, con alineación derecha).
      - Fila 2: Valor asignado (izq, aprovechando el 90% del ancho de la tarjeta sin colisión).
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.patches as patches
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(ancho_pulgadas, alto_pulgadas), dpi=dpi)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    # Contenedor exterior
    marco_box = patches.FancyBboxPatch(
        (0.04, 0.04), 0.92, 0.91,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor="#F8FAFC",
        edgecolor="#334155",
        linewidth=2.0
    )
    ax.add_patch(marco_box)

    # Cabecera institucional
    header_box = patches.FancyBboxPatch(
        (0.04, 0.81), 0.92, 0.14,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor="#1E293B",
        edgecolor="#0F172A",
        linewidth=2.0
    )
    ax.add_patch(header_box)

    ax.text(
        0.50, 0.88, f"MARCO (FRAME): {nombre_marco}",
        ha="center", va="center",
        fontsize=12.5, fontweight="bold",
        color="#F8FAFC", fontfamily="sans-serif"
    )

    n_slots = len(slots_data)
    y_start = 0.73
    y_end = 0.08
    delta_y = (y_start - y_end) / max(1, n_slots)
    h_box = min(0.086, delta_y * 0.85)

    y_pos = y_start
    for item in slots_data:
        nombre = str(item[0])
        valor = str(item[1])
        tipo = str(item[2])
        col = item[3] if len(item) > 3 else "#2563EB"

        # Caja de la ranura
        box_slot = patches.FancyBboxPatch(
            (0.07, y_pos - h_box / 2), 0.86, h_box,
            boxstyle="round,pad=0.008,rounding_size=0.015",
            facecolor="#FFFFFF",
            edgecolor="#CBD5E1",
            linewidth=1.2
        )
        ax.add_patch(box_slot)

        # Fila 1: Ranura y Tipo
        ax.text(
            0.095, y_pos + h_box * 0.22, f"• Ranura: {nombre}",
            ha="left", va="center",
            fontsize=9.2, fontweight="bold",
            color=col, fontfamily="sans-serif"
        )
        ax.text(
            0.905, y_pos + h_box * 0.22, f"Tipo: {tipo}",
            ha="right", va="center",
            fontsize=8.0, fontstyle="italic",
            color="#64748B", fontfamily="sans-serif"
        )

        # Fila 2: Valor Asignado con control de ancho y sangría
        val_display = f"Valor = {valor}"
        if len(val_display) > 85:
            val_display = val_display[:82] + "..."
        ax.text(
            0.115, y_pos - h_box * 0.22, val_display,
            ha="left", va="center",
            fontsize=8.5, fontweight="semibold",
            color="#1E293B", fontfamily="sans-serif"
        )

        y_pos -= delta_y

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    if titulo_grafica:
        ax.set_title(titulo_grafica, fontsize=11.5, fontweight="bold", color="#0F172A", pad=12, fontfamily="sans-serif")

    plt.tight_layout()
    ruta_salida_p = Path(ruta_salida)
    ruta_salida_p.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(str(ruta_salida_p), dpi=dpi, bbox_inches="tight")
    plt.close()
    return ruta_salida_p


def renderizar_diagrama_marcos_jerarquicos(
    titulo_padre: str,
    slots_padre: List[Tuple[Any, ...]],
    titulo_hijo: str,
    slots_hijo: List[Tuple[Any, ...]],
    ruta_salida: Union[Path, str],
    *,
    color_padre: str = "#1E293B",
    color_hijo: str = "#2563EB",
    titulo_grafica: Optional[str] = None,
    ancho_pulgadas: float = 12.0,
    alto_pulgadas: float = 7.5,
    dpi: int = 300,
) -> Path:
    """Renderiza dos marcos en jerarquía ontológica (Superclase e Hijo) con arista de herencia ISA y protección contra desbordes."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.patches as patches
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(ancho_pulgadas, alto_pulgadas), dpi=dpi)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    # Marco Padre (X: 0.03 a 0.46, ancho 0.43)
    p_box = patches.FancyBboxPatch(
        (0.03, 0.05), 0.43, 0.86,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor="#F8FAFC",
        edgecolor="#334155",
        linewidth=1.8
    )
    ax.add_patch(p_box)

    p_head = patches.FancyBboxPatch(
        (0.03, 0.79), 0.43, 0.12,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor=color_padre,
        edgecolor="#0F172A",
        linewidth=1.8
    )
    ax.add_patch(p_head)
    ax.text(
        0.245, 0.85, f"MARCO PADRE (Superclase):\n{titulo_padre}",
        ha="center", va="center",
        fontsize=9.5, fontweight="bold",
        color="#FFFFFF", fontfamily="sans-serif"
    )

    # Marco Hijo (X: 0.54 a 0.97, ancho 0.43)
    h_box = patches.FancyBboxPatch(
        (0.54, 0.05), 0.43, 0.86,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor="#F8FAFC",
        edgecolor="#334155",
        linewidth=1.8
    )
    ax.add_patch(h_box)

    h_head = patches.FancyBboxPatch(
        (0.54, 0.79), 0.43, 0.12,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor=color_hijo,
        edgecolor="#0F172A",
        linewidth=1.8
    )
    ax.add_patch(h_head)
    ax.text(
        0.755, 0.85, f"MARCO HIJO (Subclase Especializada):\n{titulo_hijo}",
        ha="center", va="center",
        fontsize=9.5, fontweight="bold",
        color="#FFFFFF", fontfamily="sans-serif"
    )

    # Flecha ISA
    ax.annotate(
        "",
        xy=(0.46, 0.85),
        xytext=(0.54, 0.85),
        arrowprops=dict(
            arrowstyle="-|>",
            color="#BE185D",
            lw=3.0,
            mutation_scale=22,
        ),
    )
    ax.text(
        0.50, 0.89, "HERENCIA (ISA)\nsubtipo_de",
        ha="center", va="center",
        fontsize=8.2,
        fontweight="bold",
        color="#BE185D",
        bbox=dict(boxstyle="round,pad=0.2", facecolor="#FCE7F3", edgecolor="#F472B6", alpha=0.95)
    )

    # Renderizar slots en columnas
    def render_slots_column(x_base: float, slots: List[Tuple[Any, ...]], col_theme: str):
        n = len(slots)
        y_top = 0.72
        y_bot = 0.08
        dy = (y_top - y_bot) / max(1, n)
        h = min(0.082, dy * 0.88)
        y = y_top

        for item in slots:
            s_nom = str(item[0])
            s_val = str(item[1])
            s_tip = str(item[2])

            sb = patches.FancyBboxPatch(
                (x_base + 0.02, y - h / 2), 0.39, h,
                boxstyle="round,pad=0.008,rounding_size=0.012",
                facecolor="#FFFFFF",
                edgecolor="#CBD5E1",
                linewidth=1.0
            )
            ax.add_patch(sb)

            # Sub-fila 1: Nombre (izq) y Tipo (der)
            ax.text(
                x_base + 0.035, y + h * 0.22, f"• {s_nom}",
                ha="left", va="center",
                fontsize=8.2, fontweight="bold",
                color=col_theme, fontfamily="sans-serif"
            )
            tip_str = f"[{s_tip}]"
            if len(tip_str) > 20:
                tip_str = tip_str[:18] + "...]"
            ax.text(
                x_base + 0.395, y + h * 0.22, tip_str,
                ha="right", va="center",
                fontsize=7.2, fontstyle="italic",
                color="#64748B", fontfamily="sans-serif"
            )

            # Sub-fila 2: Valor Asignado con límite seguro de caracteres
            val_str = f"= {s_val}"
            if len(val_str) > 46:
                val_str = val_str[:43] + "..."
            ax.text(
                x_base + 0.045, y - h * 0.22, val_str,
                ha="left", va="center",
                fontsize=7.6, fontweight="semibold",
                color="#1E293B", fontfamily="sans-serif"
            )

            y -= dy

    render_slots_column(0.03, slots_padre, "#1E293B")
    render_slots_column(0.54, slots_hijo, color_hijo)

    ax.set_xlim(0, 1)
    ax.set_ylim(0.01, 0.99)
    ax.axis("off")

    if titulo_grafica:
        ax.set_title(titulo_grafica, fontsize=11.5, fontweight="bold", color="#0F172A", pad=12, fontfamily="sans-serif")

    plt.tight_layout()
    ruta_salida_p = Path(ruta_salida)
    ruta_salida_p.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(str(ruta_salida_p), dpi=dpi, bbox_inches="tight")
    plt.close()
    return ruta_salida_p


# ==============================================================================
# 8. TARJETAS Y NODOS ACADÉMICOS SOBRIOS (CERO BARRAS LATERALES TIPO IA)
# ==============================================================================
def envolver_texto_pil(
    draw: ImageDraw.ImageDraw,
    texto: str,
    fuente: Any,
    ancho_max: int,
) -> List[str]:
    """Envuelve texto respetando el ancho exacto en píxeles (cero desbordes)."""
    palabras = texto.split()
    lineas: List[str] = []
    actual = ""
    for palabra in palabras:
        candidato = f"{actual} {palabra}".strip()
        bbox = draw.textbbox((0, 0), candidato, font=fuente)
        if bbox[2] - bbox[0] <= ancho_max:
            actual = candidato
        else:
            if actual:
                lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas


def dibujar_tarjeta_academica(
    draw: ImageDraw.ImageDraw,
    caja: Tuple[int, int, int, int],
    titulo: str,
    cuerpo: str,
    *,
    fuente_titulo: Any,
    fuente_cuerpo: Any,
    color_borde: Tuple[int, int, int] = (148, 163, 184),
    color_fondo: Tuple[int, int, int] = (255, 255, 255),
    color_titulo: Tuple[int, int, int] = (15, 23, 42),
    color_cuerpo: Tuple[int, int, int] = (51, 65, 85),
    color_divisor: Optional[Tuple[int, int, int]] = (226, 232, 240),
    grosor_borde: int = 2,
    radio: int = 10,
    pad_x: int = 24,
    pad_y: int = 20,
    interlineado_titulo: int = 28,
    interlineado_cuerpo: int = 27,
) -> None:
    """Dibuja un nodo/tarjeta editorial sobrio sin barras laterales de acento.

    Estándar editorial académico (IEEE/APA/Springer):
      - Contorno perimetral uniforme y fino (sin franjas verticales a la izquierda).
      - Fondo blanco o tinte institucional tenue.
      - Jerarquía por tipografía y separador horizontal discreto bajo el encabezado.
    """
    x0, y0, x1, y1 = caja
    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=radio,
        fill=color_fondo,
        outline=color_borde,
        width=grosor_borde,
    )

    ancho_texto = (x1 - x0) - 2 * pad_x
    ty = y0 + pad_y
    for linea in envolver_texto_pil(draw, titulo, fuente_titulo, ancho_texto):
        draw.text((x0 + pad_x, ty), linea, font=fuente_titulo, fill=color_titulo)
        ty += interlineado_titulo

    if color_divisor is not None:
        ty += 4
        draw.line([(x0 + pad_x, ty), (x1 - pad_x, ty)], fill=color_divisor, width=2)
        ty += 12
    else:
        ty += 8

    for parrafo in cuerpo.split("\n"):
        for linea in envolver_texto_pil(draw, parrafo, fuente_cuerpo, ancho_texto):
            draw.text((x0 + pad_x, ty), linea, font=fuente_cuerpo, fill=color_cuerpo)
            ty += interlineado_cuerpo


def dibujar_flecha(
    draw: ImageDraw.ImageDraw,
    origen: Tuple[int, int],
    destino: Tuple[int, int],
    *,
    color: Union[str, Tuple[int, int, int]] = (71, 85, 105),
    grosor: int = 4,
    largo_punta: int = 18,
    ancho_punta: int = 11,
) -> None:
    """Dibuja una flecha recta limpia anclada entre dos coordenadas exactas."""
    import math

    x1, y1 = origen
    x2, y2 = destino
    ang = math.atan2(y2 - y1, x2 - x1)
    bx = x2 - largo_punta * math.cos(ang)
    by = y2 - largo_punta * math.sin(ang)
    draw.line([(x1, y1), (bx, by)], fill=color, width=grosor)
    izq = (bx - ancho_punta * math.sin(ang), by + ancho_punta * math.cos(ang))
    der = (bx + ancho_punta * math.sin(ang), by - ancho_punta * math.cos(ang))
    draw.polygon([(x2, y2), izq, der], fill=color)


def renderizar_flujo_horizontal(
    etapas: List[Tuple[str, str]],
    ruta_salida: Union[str, Path],
    *,
    titulo_diagrama: str = "",
    pie_diagrama: str = "",
    ancho: int = 2400,
    alto: int = 660,
) -> Path:
    """Renderiza un diagrama de flujo horizontal sobrio de N etapas en PNG a 300 DPI (Pillow)."""
    paleta = [
        ((239, 246, 255), (59, 130, 246), (30, 58, 95)),
        ((240, 253, 244), (34, 197, 94), (22, 101, 52)),
        ((255, 251, 235), (217, 119, 6), (146, 64, 14)),
        ((254, 242, 242), (220, 38, 38), (153, 27, 27)),
        ((245, 243, 255), (124, 58, 237), (91, 33, 182)),
    ]
    img = Image.new("RGB", (ancho, alto), "white")
    draw = ImageDraw.Draw(img)

    def _cargar_sans(tamano: int, *, negrita: bool = False) -> Any:
        ruta = plataforma.resolver_fuente_sans(bold=negrita)
        if ruta:
            try:
                return ImageFont.truetype(str(ruta), tamano)
            except OSError:
                pass
        return ImageFont.load_default()

    f_tit_doc = _cargar_sans(28, negrita=True)
    f_tit_card = _cargar_sans(23, negrita=True)
    f_body = _cargar_sans(21, negrita=False)
    f_pie = _cargar_sans(20, negrita=False)

    y_cards_top = 110 if titulo_diagrama else 40
    y_cards_bot = alto - (110 if pie_diagrama else 40)

    if titulo_diagrama:
        bb = draw.textbbox((0, 0), titulo_diagrama, font=f_tit_doc)
        draw.text(((ancho - (bb[2] - bb[0])) // 2, 28), titulo_diagrama, font=f_tit_doc, fill=(15, 23, 42))

    n = max(1, len(etapas))
    margen = 48
    gap = 56
    cw = (ancho - 2 * margen - (n - 1) * gap) // n
    ym = (y_cards_top + y_cards_bot) // 2

    for i, (tit, desc) in enumerate(etapas):
        bg, bd, col_t = paleta[i % len(paleta)]
        x0 = margen + i * (cw + gap)
        x1 = x0 + cw
        dibujar_tarjeta_academica(
            draw,
            (x0, y_cards_top, x1, y_cards_bot),
            tit,
            desc,
            fuente_titulo=f_tit_card,
            fuente_cuerpo=f_body,
            color_borde=bd,
            color_fondo=bg,
            color_titulo=col_t,
            color_cuerpo=(30, 41, 59),
            color_divisor=bd,
            grosor_borde=3,
            radio=14,
            pad_x=22,
            pad_y=24,
        )
        if i < n - 1:
            dibujar_flecha(draw, (x1 + 8, ym), (x1 + gap - 8, ym), color=(71, 85, 105), grosor=5)

    if pie_diagrama:
        lineas_pie = envolver_texto_pil(draw, pie_diagrama, f_pie, ancho - 160)
        py = y_cards_bot + 24
        for ln in lineas_pie:
            bb = draw.textbbox((0, 0), ln, font=f_pie)
            draw.text(((ancho - (bb[2] - bb[0])) // 2, py), ln, font=f_pie, fill=(71, 85, 105))
            py += 28

    out = Path(ruta_salida)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, dpi=(300, 300))
    return out





