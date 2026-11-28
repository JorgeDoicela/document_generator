# -*- coding: utf-8 -*-
"""Lee los datos personales del archivo .env de la raíz del repositorio.

El .env es obligatorio para crear tareas y generar documentos, porque la
portada y los nombres de archivo dependen de estos datos. Se crea copiando
.env.example y rellenándolo.

La variable de entorno RUBRIC_DRIVEN_ENV permite apuntar a otro archivo (la
usan los tests para no tocar el .env real).
"""
import os
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import plataforma
else:
    from . import plataforma

def resolver_raiz() -> Path:
    """Resuelve la raíz del workspace soportando instalación editable y wheel estándar.

    Prioridad:
    1. Variable de entorno `DOCUMENT_GENERATOR_HOME`.
    2. Raíz del checkout editable (`parent.parent`) si contiene `.env`, `.env.example` o `materias/`.
    3. Directorio de trabajo actual (`Path.cwd()`) si el paquete corre instalado en `site-packages/`.
    """
    home_env = os.environ.get("DOCUMENT_GENERATOR_HOME", "").strip()
    if home_env:
        return Path(home_env).expanduser().resolve()
    base_pkg = Path(__file__).resolve().parent.parent.parent
    if any((base_pkg / marcador).exists() for marcador in (".env", ".env.example", "materias")):
        return base_pkg
    cwd = Path.cwd()
    if any((cwd / marcador).exists() for marcador in (".env", ".env.example", "materias")):
        return cwd
    return base_pkg


RAIZ = resolver_raiz()
_ARCHIVO_ENV_INICIAL = Path(os.environ.get("RUBRIC_DRIVEN_ENV") or RAIZ / ".env")
ARCHIVO_ENV = _ARCHIVO_ENV_INICIAL


def archivo_env() -> Path:
    """Devuelve la ruta activa del archivo `.env` respetando overrides en runtime y tests."""
    if ARCHIVO_ENV != _ARCHIVO_ENV_INICIAL:
        return ARCHIVO_ENV
    override = os.environ.get("RUBRIC_DRIVEN_ENV", "").strip()
    if override:
        return Path(override)
    return resolver_raiz() / ".env"

OBLIGATORIAS = {
    "NOMBRE_ESTUDIANTE": "nombre completo que va en la portada",
    "INSTITUCION": "institución que va en la portada",
    "CARRERA": "carrera que va en la portada",
    "SUFIJO_ARCHIVOS": "sufijo de los entregables, p. ej. Perez_Ana",
}

OPCIONALES = {
    "GRUPO_DEFECTO": "grupo por defecto para tareas grupales, p. ej. Grupo 1",
    "INTEGRANTES_DEFECTO": "lista de integrantes por defecto para tareas grupales separada por comas",
    "TEMA_DEFECTO": "tema documental por defecto (apa7, paper o nombre/ruta de theme.json)",
    "ESTILO_TABLA": "estilo de tablas por defecto (apa o grid)",
    "COPIAR_PDF_DESCARGAS": "copia el PDF final a la carpeta Descargas del sistema (true/false, defecto false)",
}


def copiar_pdf_descargas_activo() -> bool:
    """Devuelve True solo si el usuario habilitó explícitamente COPIAR_PDF_DESCARGAS=true."""
    env_val = os.environ.get("COPIAR_PDF_DESCARGAS")
    if env_val is not None:
        return env_val.strip().lower() in ("1", "true", "si", "sí", "yes", "on")
    ruta_env = archivo_env()
    if ruta_env.exists():
        try:
            valores = _leer_env(ruta_env)
            val = valores.get("COPIAR_PDF_DESCARGAS", "")
            return val.strip().lower() in ("1", "true", "si", "sí", "yes", "on")
        except ConfigError:
            return False
    return False


class ConfigError(Exception):
    pass


def _leer_env(ruta: Path) -> dict:
    valores = {}
    for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        if "=" not in linea:
            raise ConfigError(f"{ruta.name}, línea {n}: falta '=' en «{linea}»")
        clave, valor = linea.split("=", 1)
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        valores[clave.strip()] = valor
    return valores


def cargar() -> dict:
    """Devuelve la configuración o lanza ConfigError explicando qué falta."""
    ruta_env = archivo_env()
    if not ruta_env.exists():
        raise ConfigError(
            "No existe el archivo .env en la raíz del repositorio.\n"
            f"  Créalo con:  {plataforma.comando_copiar_env()}   y rellena tus datos."
        )
    valores = _leer_env(ruta_env)
    faltan = [f"  - {k}: {desc}" for k, desc in OBLIGATORIAS.items() if not valores.get(k)]
    if faltan:
        raise ConfigError("Faltan datos en .env:\n" + "\n".join(faltan))
    return valores


def cargar_o_salir() -> dict:
    try:
        return cargar()
    except ConfigError as e:
        sys.exit(f"Error de configuración: {e}")
