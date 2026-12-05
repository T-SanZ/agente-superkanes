# Lab 4 · Tu agente usa herramientas (y sale a internet) · Sesión 4 · 180'

| Ficha | |
|---|---|
| Tipo | Construye · 65 % de lab |
| Rama de inicio → fin | `s4-start` → `s4-end` (`s4-start` ya trae la Sesión 3 resuelta: nadie arranca atrás) |
| Entregable | `pytest tests/lab4 -k base` en verde + **tu URL pública** en el chat |
| Rúbrica | R6 (API externa) · R7 (despliegue) |

## Lo que vas a aprender

Al terminar podrás:
1. **Explicar** el ciclo de tool calling: quién decide, quién ejecuta y cómo vuelve el resultado al modelo.
2. **Definir** una herramienta con nombre, descripción y JSON Schema, y **validar** los argumentos que manda el modelo.
3. **Integrar** una API externa con timeout y fallas traducidas a un mensaje que el usuario entiende.

## Escenario

Le preguntas a tu agente «¿El lunes 8 de diciembre hay clase?» y responde «No lo encuentro en los documentos». Tiene razón: ningún PDF dice qué día es hoy ni qué días son festivos este año. Hoy le das **herramientas**: funciones tuyas que el modelo puede *pedir* que ejecutes.

## Conceptos

### 1 · El ciclo (el modelo pide, tú ejecutas)

```
mensajes + tools ──► modelo ──┬─ responde texto ─────────────────────────► FIN
                              └─ responde tool_calls [{id, name, arguments}]
                                     │
                     TU código: valida → ejecuta → {"role": "tool", "tool_call_id": id, "content": resultado}
                                     │
                                     └──────────────► modelo (otra vuelta, con el resultado en el historial)
```

- El modelo **nunca** ejecuta código: devuelve el nombre de la función y sus argumentos en JSON.
- Cada resultado vuelve con el **mismo `tool_call_id`**. Sin él, la API responde 400.
- Cada vuelta **reenvía todo el historial** (Sesión 1): una pregunta con herramienta cuesta al menos 2 llamadas.

### 2 · El contrato: nombre, descripción y schema

El modelo decide **solo con lo que lee**: el nombre, la descripción y el JSON Schema de los argumentos. Una descripción vaga produce una herramienta que nunca se usa o que se usa para todo.

```bash
python -m tools.show      # imprime exactamente lo que el modelo ve de tus herramientas
```

Aquí el schema sale de un modelo de Pydantic. Una sola definición sirve para dos cosas: **describirle** la herramienta al modelo y **validar** lo que el modelo manda. Los argumentos del modelo son entrada no confiable, igual que el body de un request.

### 3 · Las APIs externas fallan

| Falla | Qué haces | Qué ve el modelo |
|---|---|---|
| Argumento fuera de rango (`anio: 1800`) | Validas **antes** de llamar: no gastas la llamada | `{"error": "argumentos inválidos…"}` |
| La API tarda | `timeout=5`: no dejas al usuario esperando 30 s | `{"error": "no respondió en 5 s…"}` |
| La API se cae (5xx) | Traduces el código a una frase | `{"error": "está caída (HTTP 500)…"}` |
| Un bug tuyo | `Registry.execute` nunca lanza: devuelve el error | `{"error": "la herramienta falló…"}` |

El modelo lee el error y se lo explica al usuario **sin inventar el dato** (regla 2 del system prompt).

> **Experiencia de campo** · *[HIPÓTESIS, se mide el 20-nov]*: la pregunta con herramienta gasta ~2× los tokens de una pregunta directa, porque el historial se reenvía en la segunda vuelta.

### 4 · Cuándo NO usar una herramienta

Si la respuesta está en tus documentos, el RAG basta. Si es conocimiento general, el modelo basta. La herramienta es para lo que **cambia** (fechas, precios, clima) o lo que **hace** algo (crear un ticket). Cada herramienta que agregas es una opción más para equivocarse.

## Laboratorio

### Antes de empezar (2')

```bash
git fetch origin
git stash                 # solo si tenías cambios propios de la Sesión 3
git switch s4-start
pip install -r requirements-dev.txt
python -m rag.ingest      # vuelve a crear data/index.json en esta rama
pytest tests -q           # lab4 en rojo (13 failed) y lo demás en verde: así se arranca
```

Tu `.env` no cambia: Git no lo toca al cambiar de rama.

Trabajas en `tools/calendario.py`, `agent/tool_loop.py`, `tools/festivos.py` y `app/main.py`, en los bloques marcados `# ---------- BASE/RETO/EXTRA ----------`.
**Viene resuelto:** `tools/base.py` (`Tool`, `Registry.execute`), `tools/documentos.py` y `agent/ask_tools.py`.

| # | Nivel | Qué haces | Prueba / resultado esperado |
|---|---|---|---|
| P0 | — | **Deploy** (ver «Paso a producción»): lánzalo al empezar; corre solo mientras avanzas | `Equipo N: deploy lanzado` |
| P1 | — | `python -m tools.show` → ¿qué campos ve el modelo? | 2 bloques JSON |
| P2 | BASE 1 | `ProximaSesionArgs` (`pattern` + `description`), descripción de la herramienta y `proxima_sesion()` | `pytest tests/lab4 -k "schema or interna"` → 2 passed |
| P3 | BASE 2 | Completa los `____` de `run_tools()` | `pytest tests/lab4 -k "base and loop"` → 2 passed |
| P4 | — | Con Azure: `python -m agent.ask_tools "¿Cuándo es la próxima sesión?" --trace` y `"¿Qué es un token?" --trace` | La primera usa 🔧, la segunda no |
| P5 | BASE 3 | `pytest tests/lab4 -k error` y lee el `{"error": …}` que recibió el modelo | **`pytest tests/lab4 -k base` → 5 passed = BASE completa** |
| P6 | RETO 1 | `FestivosArgs` con `ge`/`le` | `pytest tests/lab4 -k valida` |
| P7 | RETO 2 | `festivos_colombia()`: timeout y cada falla traducida | `pytest tests/lab4 -k reto` → 5 passed · con Azure: «¿El 8 de diciembre es festivo?» |
| P8 | — | Tu URL: `/docs`, `/healthz?deep=true` | `Equipo N: https://…` en el chat |
| P9 | EXTRA | Tope de vueltas (`STEP_LIMIT`), todas las `tool_calls` de una respuesta, y `POST /agent` | `pytest tests/lab4 -k extra` → 3 passed |

## Paso a producción (P0 y P8)

En Azure for Students el *build* en la nube está bloqueado (`TasksOperationsNotAllowed`). Por eso la imagen se construye en **GitHub Codespaces**, que ya trae Docker y Azure CLI.

1. En GitHub: **Code → Codespaces → Create codespace on `s4-start`** (2–4 min la primera vez).
2. Arrastra tu `.env` (y tus documentos a `data/equipo/`) al explorador del Codespace.
3. En la terminal:
   ```bash
   az login --use-device-code          # abre el link, pega el código, entra con la cuenta de tu recurso
   python -m rag.ingest                # crea data/index.json (viaja dentro de la imagen)
   bash infra/deploy.sh                # 6–10 min la primera vez; redeploy: 2–4 min
   ```
4. Al final imprime tu URL. Pruébala: `/healthz?deep=true` debe decir `"model": "ok"`.

**¿Tienes Docker Desktop?** El mismo `bash infra/deploy.sh` funciona en tu máquina.
**Redeploy** (después de cada sesión): `git pull` → `python -m rag.ingest` → `bash infra/deploy.sh`.

## Quiz

5 preguntas en Google Forms al final de la sesión. Una de ellas repasa la Sesión 3.

## Reto y tarea

- **Reto:** cambia la API común por una de [`tools/apis.md`](../tools/apis.md) que le sirva a **tu** institución, con su simulador y sus pruebas.
- **Tarea para el sábado (S5):** (1) BASE en verde; (2) tu URL respondiendo; (3) escribe 3 preguntas que tu agente debería recordar entre turnos («Me llamo…», «Soy del programa…»).

## Sigue aprendiendo

- Microsoft · *Generative AI for Beginners*, lección 11: [Integrating with function calling](https://github.com/microsoft/generative-ai-for-beginners/tree/main/11-integrating-with-function-calling)
- OpenAI · [Function calling](https://platform.openai.com/docs/guides/function-calling)
- Azure · [Function calling con Azure OpenAI](https://learn.microsoft.com/azure/ai-foundry/openai/how-to/function-calling)
- Anthropic · [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents): empieza por lo más simple que funcione

## Solución

Rama `s4-end`.
