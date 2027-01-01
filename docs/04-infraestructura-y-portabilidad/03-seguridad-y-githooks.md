# Seguridad, Privacidad de Datos y Git Hooks

Este documento describe la arquitectura de seguridad del repositorio, las políticas de aislamiento de información sensible y la implementación de controles automáticos pre-commit para prevenir fugas accidentales de datos personales o credenciales hacia el control de versiones.

---

## 1. Modelo de Aislamiento de Variables (`.env`)

El archivo `.env` almacena la configuración de identidad del estudiante que se inyecta dinámicamente en las portadas de los documentos y en los nombres de archivo generados.

### Directiva Inviolable:
* El archivo `.env` **nunca se versiona en Git**.
* Su nombre está explícitamente listado en `.gitignore`.
* En su lugar, el repositorio distribuye [.env.example](../../.env.example) como molde estructurado.

```
[Entorno de Trabajo]                   [Control de Versiones (Git)]
├── .env.example (Molde público) ──────► Versionado en Git
└── .env (Configuración local activa) ──► BLOQUEADO por .gitignore y Hook Pre-Commit
```

---

## 2. Hook de Seguridad Pre-Commit (`.githooks/pre-commit`)

Para mitigar el riesgo de que un usuario ejecute `git add -f .env` o intente subir credenciales de forma involuntaria, el repositorio provee un hook de seguridad automatizado en `.githooks/pre-commit`.

### Activación Automática:
Al ejecutar `./setup.sh`, `.\setup.ps1` o `setup.bat`, se ejecuta la directiva de Git:
```bash
git config core.hooksPath .githooks
```

### Lógica de Inspección del Hook:

```bash
#!/usr/bin/env bash
set -euo pipefail

STAGED_FILES=$(git diff --cached --name-only)

# 1. Comprobar que .env nunca esté en staging
if echo "$STAGED_FILES" | grep -E '(^|/)\.env$' >/dev/null 2>&1; then
    echo "[ERROR DE SEGURIDAD] Se intentó hacer commit del archivo .env." >&2
    exit 1
fi

# 2. Proteger el workspace privado (materias/*, themes/local/* y themes/.previews/* excepto .gitkeep)
PRIVATE_STAGED=$(echo "$STAGED_FILES" | grep -E '^(materias/|themes/local/|themes/\.previews/)' | grep -vE '^(materias|themes/local|themes/\.previews)/\.gitkeep$' || true)
if [ -n "$PRIVATE_STAGED" ]; then
    echo "[ERROR DE PRIVACIDAD] Se intentó hacer commit de archivos privados:" >&2
    echo "$PRIVATE_STAGED" >&2
    exit 1
fi

# 3. Análisis estático de credenciales en diff staged (excluyendo el propio hook)
# Inspecciona patrones de tokens de GitHub (ghp_*), claves privadas PEM y tokens personales
# definidos en BLOCKED_PATTERNS dentro de .githooks/pre-commit.

exit 0
```

---

## 3. Política de Privacidad del Repositorio y Controles Adicionales

El repositorio está diseñado para operar de forma segura en modalidad **Pública (Open Source)**:

1. **Aislamiento de Workspace y Datos Privados:** `.env`, `materias/*`, `themes/local/*` y `themes/.previews/*` (conservando solo sus `.gitkeep`) permanecen ignorados en `.gitignore`.
2. **Protección de Propiedad Intelectual:** Los enunciados docentes, entregables personales y logos institucionales propios nunca se versionan en el repositorio público.
3. **Exportación a Descargas Opt-in:** La copia automática del PDF final a la carpeta de Descargas del usuario permanece desactivada por defecto (`COPIAR_PDF_DESCARGAS=false`) y nunca se ejecuta en entornos de pruebas (`unittest` / `pytest` / rutas temporales).
4. **Validación de Rutas en CLI:** Los comandos de creación y gestión (`cmd_materia`, `cmd_tarea`) validan nombres y rutas para prevenir *path traversal* fuera de `materias/`.
5. **Reporte de Vulnerabilidades:** Consulta la política completa en [SECURITY.md](../../SECURITY.md).

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
