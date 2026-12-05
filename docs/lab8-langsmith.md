# Lab 8 · EXTRA (demo de cierre) · Las mismas trazas en una herramienta profesional

En el lab construiste la observabilidad a mano: una línea JSON por petición, `X-Cost-USD`, `X-Tokens` y `/metrics`.
Las plataformas de observabilidad de LLM (LangSmith, Langfuse, Azure AI Foundry tracing…) muestran **lo mismo**,
pero como un árbol navegable: cada paso del agente con su entrada, su salida, sus tokens y su latencia.

Rama: `s8-langsmith` (sale de `s8-end`). Código: `obs/langsmith.py`.

## 1 · Encenderlo (2 min)

En [smith.langchain.com](https://smith.langchain.com) → **Settings → API Keys → Create API Key**. En tu `.env`:

```
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=lsv2_...
LANGSMITH_PROJECT=lumen-s8
# LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com   ← SOLO si tu cuenta es UE (si no, 403 Forbidden)
```

Sin esas variables no se envía nada: el agente y las pruebas funcionan igual.

```bash
uvicorn app.main:app
```

## 2 · Tres preguntas para la demo

```bash
# a) RAG: búsqueda + una llamada al modelo
curl -i -X POST localhost:8000/chat -H "Content-Type: application/json" -d '{"question":"¿Qué es un embedding?"}'

# b) Agente con herramienta: el grafo decide llamar a festivos_colombia
curl -X POST localhost:8000/agent -H "Content-Type: application/json" \
  -d '{"question":"¿Cuáles son los festivos de Colombia en diciembre de 2026?","thread_id":"demo-s8"}'

# c) Misma conversación (memoria): mismo thread_id
curl -X POST localhost:8000/agent -H "Content-Type: application/json" \
  -d '{"question":"¿Y cuál cae más cerca de Navidad?","thread_id":"demo-s8"}'
```

## 3 · Qué mostrar en LangSmith (proyecto `lumen-s8`)

| En LangSmith | Lo que ya conocían del lab |
|---|---|
| Fila `POST /chat` → metadata `rid` | el `X-Request-ID` y el `rid` de la línea JSON (búsquenlo en ambos lados) |
| metadata `costo_usd`, `tokens_in/out` | `X-Cost-USD`, `X-Tokens` (mismo número) |
| paso `buscar_en_chroma` (retriever) con los chunks y su `score` | las `sources` de la respuesta |
| paso `ChatOpenAI`: prompt del sistema (con el canario de S6), fuentes delimitadas, respuesta | lo que antes solo veían con `LOG_PROMPTS=1` |
| `POST /agent` → `LangGraph` con sus nodos (`agent`, `ruta`, `tools`) y el paso `festivos_colombia` (tool) con sus argumentos y su resultado | `tools_used` y `steps` |
| vista **Threads**: `demo-s8` con las dos preguntas | el `thread_id` y la memoria del Lab 5 |
| columna de latencia por paso | `ms` y `ms_modelo` de la línea JSON |

Mensaje de cierre: **la herramienta no mide nada que ustedes no estén midiendo ya**. Les ahorra construir el tablero
y les da búsqueda, filtros y comparación entre versiones del prompt. Lo que no cambia es la disciplina: un rid por petición,
costo por llamada y prompts versionados.

## Ojo

- **Datos**: con LangSmith encendido, las preguntas y los chunks **salen** a un tercero. En S8 RETO 2 tapamos los prompts en el log;
  aquí van completos. En producción eso es una decisión de privacidad, no un detalle técnico.
- El costo «de LangSmith» puede salir vacío porque el deployment se llama `chat`, no `gpt-5-mini`. El nuestro va en la metadata `costo_usd`.
- Las pruebas no envían trazas (`tests/conftest.py` fuerza `LANGSMITH_TRACING=false`), aunque tu `.env` lo tenga encendido.
