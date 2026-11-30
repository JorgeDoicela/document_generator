# Ecosistema de Agentes, Harnesses y Uso con API Keys (BYOK)

`document_generator` está diseñado como un **motor documental y auditor determinista 100% local**. El repositorio no contiene ningún cliente LLM propietario ni exige claves de API de modelos de lenguaje para funcionar: la generación de `.docx`, `.tex`, `.typ`, `.pdf`, la extracción de temas (`.docx`/`.pdf`), la importación de rúbricas y la verificación bibliográfica (`Crossref`, `OpenAlex`, `OpenLibrary`) se ejecutan localmente sin costo adicional.

La capa de asistencia por Inteligencia Artificial vive completamente desacoplada en `.agents/AGENTS.md` y `.agents/skills/`, lo que permite operar el proyecto bajo **tres modalidades independientes** según el presupuesto y las herramientas del usuario.

---

## 1. Modalidades de Operación

| Modalidad | Requiere suscripción | Requiere API key | Costo operativo | Cuándo conviene |
|---|---|---|---|---|
| **1. Uso 100% local (sin IA)** | No | No | Gratuito | Redacción manual en `documento.md` o `generar_documento.py`, CI/CD y entornos sin acceso a LLMs. |
| **2. Harness con suscripción mensual** | Sí (plan fijo) | No | Tarifa mensual del proveedor | Uso intensivo diario en IDEs o CLIs agénticos con cuota incluida (Antigravity IDE, Claude Pro/Max, Cursor). |
| **3. Harness BYOK (*Bring Your Own Key*)** | No | Sí (pago por token) | Pago estricto por consumo | Uso esporádico o control fino de gasto usando tokens de DeepSeek, Anthropic (Claude), Google Gemini u OpenRouter sin suscripción mensual. |

---

## 2. Cómo Operar con Harnesses de IA (Suscripción o API Key)

Un **harness** (entorno ejecutor de agente) es la aplicación que conecta un modelo de lenguaje con la terminal y el sistema de archivos local para leer consignas, invocar el CLI `./tareas` y auditar los resultados.

### Matriz de Compatibilidad de Harnesses

| Harness | Tipo de entorno | Suscripción | API Key (BYOK) | Proveedores habituales en BYOK | Descubrimiento de `.agents/` |
|---|---|---|---|---|---|
| **Antigravity IDE** | IDE agéntico | Sí | Según plan | Modelos integrados | Automático (`.agents/AGENTS.md` y `.agents/skills/`). |
| **OpenCode** | CLI open-source | Opcional | Sí (nativo) | DeepSeek, Claude, OpenRouter, Gemini, OpenAI, modelos locales (Ollama) | Indicar al iniciar sesión que lea `.agents/AGENTS.md` y `.agents/skills/`. |
| **Claude Code** | CLI oficial | Sí (Pro/Max) | Sí (`ANTHROPIC_API_KEY`) | Anthropic Console (pago por token) | Indicar al iniciar sesión que lea `.agents/AGENTS.md` y `.agents/skills/`. |
| **Cline / Roo Code** | Extensión VS Code | No | Sí (nativo) | DeepSeek, Claude, OpenRouter, Gemini, OpenAI, Ollama | Indicar al iniciar sesión que lea `.agents/AGENTS.md` y `.agents/skills/`. |
| **Gemini CLI** | CLI oficial | Opcional | Sí (`GEMINI_API_KEY`) | Google AI Studio / Vertex AI | Indicar al iniciar sesión que lea `.agents/AGENTS.md` y `.agents/skills/`. |
| **Cursor / Windsurf** | IDE | Sí | Sí (modo BYOK) | OpenAI, Claude, Gemini, DeepSeek (vía endpoint compatible) | Indicar en el chat inicial o reglas del IDE que consulte `.agents/AGENTS.md`. |

### Flujo de Arranque en Harnesses Externos (OpenCode, Claude Code, Cline, etc.)

Para trabajar pagando únicamente por tokens consumidos (sin suscripción mensual):

1. **Instalar el harness elegido** (por ejemplo, OpenCode, Claude Code o la extensión Cline/Roo Code en VS Code).
2. **Configurar la API key en el harness o en las variables de entorno del sistema** (por ejemplo, `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`, `GEMINI_API_KEY` o `OPENROUTER_API_KEY`). No es necesario añadirla al `.env` del repositorio.
3. **Aprovisionar el entorno del proyecto una sola vez:**
   ```bash
   ./setup.sh            # o .\setup.ps1 en Windows
   cp .env.example .env  # completar datos del autor/estudiante
   ./tareas verificar
   ```
4. **Iniciar la sesión del agente** apuntando a las directrices del repositorio:
   > *"Lee `.agents/AGENTS.md` y aplica las skills de `.agents/skills/`. Extrae el formato y resuelve la tarea con el archivo en Descargas."*

A partir de ese punto, el agente del harness ejecuta de forma autónoma el pipeline estándar del proyecto (`tareas temas --extraer`, `tareas tarea`, `tareas rubrica --importar`, `tareas esqueleto`, `tareas generar --verificar-citas`, auditoría visual con `pymupdf` y `tareas marcar lista`).

---

## 3. Elección de Proveedor en Modo Pago por Token (BYOK)

- **DeepSeek (`deepseek-chat` / `deepseek-reasoner`):** costo muy bajo por millón de tokens; adecuado para redacción técnica extensa, estructuración en `documento.md` y scripts `generar_documento.py`. Si se requieren auditorías visuales de PDFs/imágenes con visión multimodal, combinar con un modelo con soporte de visión.
- **Anthropic Claude (`claude-sonnet` / `claude-opus` vía API):** alta precisión en seguimiento de instrucciones largas (`.agents/skills/`), programación Python/OpenXML y revisión visual de páginas PDF renderizadas.
- **Google Gemini (`gemini-2.5-pro` / `gemini-2.5-flash` vía Google AI Studio):** ventana de contexto amplia y soporte multimodal nativo para leer PDFs completos y capturas de pantalla.
- **OpenRouter:** punto único de entrada con una sola API key para alternar entre DeepSeek, Claude, Gemini y modelos abiertos desde el mismo harness (OpenCode, Cline o Roo Code).

---

## 4. Reglas de Seguridad para Credenciales y Claves de API

1. **Separación de responsabilidades:** el archivo `.env` de la raíz de `document_generator` almacena exclusivamente los metadatos del autor/estudiante y preferencias de exportación (`NOMBRE_ESTUDIANTE`, `INSTITUCION`, `CARRERA`, `TEMA_DEFECTO`, `COPIAR_PDF_DESCARGAS`). Las API keys del harness deben gestionarse en la configuración del propio harness o en variables de entorno del sistema operativo.
2. **Prohibición de versionado:** jamás escribir API keys, tokens ni contraseñas en `TAREA.md`, `MATERIA.md`, `generar_documento.py`, `documento.md` ni en ningún archivo dentro de `docs/` o `.agents/`.
3. **Protección preventiva:** activar los hooks del repositorio (`git config core.hooksPath .githooks`) para bloquear automáticamente commits que contengan `.env` o patrones de secretos.

---

- [Volver al Índice General](../00-indice-general.md)
- [Volver al README](../../README.md)
