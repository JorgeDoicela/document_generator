# Política de Seguridad

## Protección de Datos y Privacidad

Este repositorio está diseñado bajo un esquema de **lista blanca** en `.gitignore` para evitar la exposición accidental de datos personales, credenciales o trabajos académicos privados:

- `.env` permanece siempre fuera del control de versiones.
- `materias/*`, `themes/local/*` y `themes/.previews/*` (excepto sus archivos `.gitkeep`) permanecen excluidos de Git y bloqueados por `.githooks/pre-commit`.
- La copia automática de PDFs a la carpeta Descargas del sistema está desactivada por defecto (`COPIAR_PDF_DESCARGAS=false`).

Para activar los controles preventivos locales en tu clon del repositorio:

```bash
git config core.hooksPath .githooks
```

## Reporte de Vulnerabilidades

Si detectas un problema de seguridad (p. ej., path traversal en comandos CLI, fuga de variables en hooks, manejo inseguro de subprocesos o validación XML/HTTP):

1. No abras un issue público con detalles explotables.
2. Reporta el hallazgo directamente al mantenedor a través de los canales privados del repositorio en GitHub (*Security Advisories*).
3. Incluye pasos mínimos de reproducción y la versión afectada (`python -c "import plantillas; print(plantillas.__version__)"`).
