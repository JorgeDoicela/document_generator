# Soporte Multiplataforma (Linux, macOS y Windows)

El repositorio está concebido bajo el principio de **paridad multiplataforma estricta**: cualquier desarrollador o estudiante debe poder clonar el repositorio, ejecutar el script de aprovisionamiento de su sistema operativo y disponer de un entorno idéntico y plenamente funcional.

---

## 1. Matriz de Compatibilidad y Equivalencias

| Función | Linux / macOS (Bash) | Windows (PowerShell / CMD) |
|---|---|---|
| Script de Inicialización | `./setup.sh` | `.\setup.ps1` o `setup.bat` |
| Invocador CLI | `./tareas <comando>` | `.\tareas.ps1 <comando>` o `tareas.bat <comando>` |
| Atajos de Terminal | `make <target>` | `make <target>` (soporta `OS=Windows_NT`) |
| Intérprete Virtual | `.venv/bin/python` | `.venv\Scripts\python.exe` |
| Binario LibreOffice | `/usr/bin/soffice`, `/Applications/...` o `SOFFICE_BIN` | `Program Files\LibreOffice\program\soffice.com` / `soffice.exe` o `SOFFICE_BIN` |
| Carpeta de Descargas | `XDG_DOWNLOAD_DIR`, `~/Descargas` o `~/Downloads` | Registro Windows (`User Shell Folders`) o `%USERPROFILE%\Downloads` |
| Caché LibreOffice | `~/.cache/lo-tmp` y `~/.cache/lo-perfil` | `%LOCALAPPDATA%\document_generator\lo-tmp` y `lo-perfil` |
| Configuración de Git Hooks | `git config core.hooksPath .githooks` | `git config core.hooksPath .githooks` |

---

## 2. Wrappers de Línea de Comandos

Para evitar que el usuario deba recordar rutas relativas hacia `.venv` o activar el entorno virtual manualmente en cada sesión de terminal, se desarrollaron wrappers nativos para ambos entornos:

### Wrapper POSIX (`./tareas`):

```bash
#!/usr/bin/env bash
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")" && pwd)"
VENV_PY="$RAIZ/.venv/bin/python"

if [ ! -f "$VENV_PY" ]; then
    echo "[ERROR] No se encontró el entorno virtual en $RAIZ/.venv" >&2
    echo "        Ejecuta primero: ./setup.sh" >&2
    exit 1
fi

exec "$VENV_PY" "$RAIZ/plantillas/tareas.py" "$@"
```

### Wrapper Windows Batch (`tareas.bat`):

```batch
@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

set "AQUI=%~dp0"
set "PYTHON_VENV=%AQUI%.venv\Scripts\python.exe"

if not exist "%PYTHON_VENV%" (
    echo [!] No se encontro el entorno virtual en .venv.
    echo [*] Ejecutando setup.bat para inicializar el entorno...
    call "%AQUI%setup.bat"
    if errorlevel 1 exit /b !errorlevel!
)

"%PYTHON_VENV%" "%AQUI%plantillas\tareas.py" %*
exit /b %errorlevel%
```

### Wrapper Windows PowerShell (`tareas.ps1`):

```powershell
#Requires -Version 5.1
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$scriptTareas = Join-Path $PSScriptRoot "plantillas\tareas.py"

if (-not (Test-Path -Path $venvPython -PathType Leaf)) {
    Write-Host "[!] No se encontro el entorno virtual en .venv."
    Write-Host "[*] Ejecutando setup.ps1 para inicializar el entorno..."
    & (Join-Path $PSScriptRoot "setup.ps1")
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

$ErrorActionPreference = "Continue"
& $venvPython $scriptTareas @args
exit $LASTEXITCODE
```

Los tres wrappers garantizan paso transparente de argumentos (`$@`, `%*` y `@args`), codificación UTF-8 forzada en consola y propagación exacta de los códigos de salida.

---

## 3. Normalización Git y Fin de Línea (`.gitattributes` y `.editorconfig`)

Para evitar problemas de saltos de línea (CRLF vs LF) entre Windows y sistemas Unix, así como corrupción de archivos binarios, se establecieron políticas estrictas en `.gitattributes`:

```gitattributes
# Por defecto, normalizar saltos de línea a LF en checkout/commit
* text=auto eol=lf

# Scripts ejecutables y de configuración
*.sh text eol=lf
.githooks/* text eol=lf
*.bat text eol=crlf
*.cmd text eol=crlf
*.ps1 text eol=crlf
*.py text eol=lf
*.md text eol=lf
*.json text eol=lf
*.yml text eol=lf
*.yaml text eol=lf
Makefile text eol=lf
tareas text eol=lf

# Archivos binarios que no deben ser modificados por filtros de texto
*.docx binary
*.pdf binary
*.png binary
*.jpg binary
*.jpeg binary
*.zip binary
```

---

## 4. Detección Aislada de LibreOffice

La exportación de archivos `.docx` a formato PDF requiere el motor de LibreOffice. El sistema implementa una resolución adaptativa y un mecanismo de ejecución sandbox en `plantillas/cli/servicio_pdf.py` (con aislamiento de grupo de procesos `os.setpgrp` y límite de cuota `setrlimit` de 2 GiB en POSIX, `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` y `taskkill /F /T` en Windows, timeout de 300 s, perfil temporal aislado por ejecución y pre-auditoría visual determinística `auditar_pdf_visual()` con `pymupdf` para detectar páginas en blanco, caracteres rotos `U+FFFD` y páginas con figuras):

```mermaid
flowchart TD
    A["Invocación de tareas pdf"] --> B{"¿SOFFICE_BIN definido en entorno?"}
    B -->|Sí| C["Usar ruta especificada"]
    B -->|No| D{"shutil.which('soffice') o 'libreoffice'"}
    D -->|Encontrado| E["Usar binario del PATH"]
    D -->|No encontrado| F{"Inspeccionar rutas estándar conocidas\n(/Applications, Program Files...)"}
    F -->|Localizado| G["Usar binario detectado"]
    F -->|No encontrado| H["Advertencia informativa:\nGeneración DOCX completada;\nexportar PDF manualmente."]
```

### Rutas Estándar Inspeccionadas Automáticamente:
* **Linux:** `/usr/bin/soffice`, `/usr/local/bin/soffice`, `~/.nix-profile/bin/soffice`, `/snap/bin/libreoffice`.
* **macOS:** `/Applications/LibreOffice.app/Contents/MacOS/soffice`, `~/Applications/LibreOffice.app/Contents/MacOS/soffice`.
* **Windows:** `%ProgramFiles%\LibreOffice\program\soffice.com` (o `soffice.exe`), `%ProgramFiles(x86)%\LibreOffice\program\soffice.com` (o `soffice.exe`), `%LOCALAPPDATA%\Programs\LibreOffice\program\soffice.com`.

---

## 5. Prevención de Restricciones del Sistema de Archivos en Windows (NTFS)

Para garantizar que el repositorio clone y opere sin errores en entornos Windows sin configuración especial:

1. **Prevención de `MAX_PATH` (260 caracteres):**
   - Las rutas relativas de enunciados e insumos dentro de `materias/` se mantienen concisas y normalizadas (ej. `enunciado_tarea_5.pdf` en lugar de títulos docentes que excedían los 120 caracteres en un solo archivo).
   - Esto previene el error crítico de Git en Windows `unable to create file ...: Filename too long`.
2. **Eliminación de Colisiones Case-Insensitive:**
   - NTFS no distingue mayúsculas de minúsculas por defecto en rutas (`case-preserving` pero `case-insensitive`).
   - El índice de Git se audita continuamente para garantizar que no existan archivos con el mismo nombre y diferente capitalización (ej. `EJERCICIO.pdf` vs. `Ejercicio.pdf`).
3. **Manejo de Aislamiento de Procesos en Windows:**
   - La capa de abstracción `plantillas/nucleo/plataforma.py` aplica banderas de creación `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW` en `subprocess.Popen` y terminación limpia con `taskkill /F /T /PID` para erradicar procesos huérfanos de LibreOffice sin recurrir a llamadas exclusivas de POSIX (`os.killpg` o `resource.setrlimit`).

---

## 6. Capa de Abstracción del Sistema Operativo (`plantillas/nucleo/plataforma.py`)

Toda lógica dependiente del SO se centraliza en `plataforma.py` para evitar condicionales dispersos en motores o CLI:

| Categoría | Funciones Públicas |
|---|---|
| **Detección de SO y UTF-8** | `es_windows()`, `es_macos()`, `configurar_consola_utf8()`, `entorno_utf8()`. |
| **Entorno Virtual y Rutas** | `ruta_python_venv()`, `comando_python_venv_relativo()`, `comando_copiar_env()`, `rutas_equivalentes()`, `nombre_proyecto()`, `directorio_cache_base()`, `es_ruta_temporal()`, `directorio_descargas()`. |
| **Detección de Motores PDF** | `buscar_libreoffice()`, `listar_compiladores_latex()`, `buscar_compilador_latex()`, `buscar_typst()`, `instrucciones_instalacion_motor()`. |
| **Aislamiento de Subprocesos** | `entorno_libreoffice()`, `kwargs_proceso_aislado()`, `terminar_arbol_procesos()`. |
| **Resolución de Fuentes del Sistema** | `resolver_fuente_monospace()`, `resolver_fuente_sans()`. |

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
