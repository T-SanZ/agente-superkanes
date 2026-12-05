# Lab 5 · Tu agente recuerda (LangGraph + memoria) · Sesión 5 · 240'

| Ficha | |
|---|---|
| Tipo | Construye · 65 % de lab |
| Rama de inicio → fin | `s5-start` → `s5-end` (`s5-start` ya trae la Sesión 4 resuelta) |
| Entregable | `pytest tests/lab5 -k base` en verde + `POST /agent` con `thread_id` que recuerda, en tu URL |
| Rúbrica | R5 Memoria (10) |

## Lo que vas a aprender

Al terminar podrás:
1. **Distinguir** la memoria de corto plazo (el historial de UNA conversación) de la de largo plazo, y **calcular** su costo.
2. **Modelar** el agente como grafo: estado, nodos y aristas, incluida una arista condicional.
3. **Persistir** la conversación por `thread_id` con un checkpointer que sobrevive a un reinicio.

## Escenario

Tu API de la Sesión 3 es **sin estado**: le dices «Me llamo Ana» y en el siguiente request no sabe quién eres. Eso estuvo bien para escalar. Pero un asistente institucional necesita seguir el hilo («¿y el de mañana?», «¿cómo me llamo?»). Hoy le das memoria **sin** volver a guardar estado en el proceso.

## Conceptos

### 1 · El historial ES la memoria (y se paga)

El modelo no recuerda nada: recuerda lo que **tú le reenvías** (Sesión 1). Memoria de corto plazo = el historial de esta conversación. Largo plazo = un resumen o datos guardados que sobreviven a la conversación.
Costo: cada turno reenvía todo. Con 10 turnos de ~150 tokens, el turno 10 manda ~1.500 tokens de historial. *[HIPÓTESIS: estimado, se mide en vivo]*

### 2 · El grafo es el loop de la Sesión 4, dibujado

```
START ─► agent ──¿pidió herramientas?── sí ─► tools ─┐
           ▲            │ no                         │
           │           END                           │
           └─────────────────────────────────────────┘
```

| Pieza | En el código | En la Sesión 4 era… |
|---|---|---|
| Estado | `State`: `messages` (con reducer `operator.add`) + `resumen` | la lista `messages` |
| Nodo `agent` | llama al modelo con las herramientas | la llamada dentro del `for` |
| Nodo `tools` | ejecuta TODAS las `tool_calls` | el `for call in msg.tool_calls` |
| Arista condicional | `ruta()` → `"tools"` o `END` | `if not msg.tool_calls: return` |

**El reducer:** cada nodo devuelve **solo lo nuevo** (`{"messages": [nuevo]}`) y LangGraph lo **suma** al estado.

### 3 · La memoria es del checkpointer, no de tu proceso

El checkpointer guarda el estado al final de cada paso, bajo un `thread_id`. Mismo `thread_id` = misma conversación; otro = otra persona. Tu API sigue sin estado: el estado vive en el checkpointer.

| Checkpointer | Dónde vive | Sobrevive a… |
|---|---|---|
| `MemorySaver` | RAM del proceso | nada: un reinicio lo borra |
| `SqliteSaver` | un archivo `.db` | un reinicio del proceso, **no** a que Azure cambie el contenedor |
| Postgres / Cosmos DB | un servicio aparte | todo; es lo de producción |

> **Experiencia de campo** · [HIPÓTESIS, se verifica en la sesión]: con escala a cero, Container Apps apaga el contenedor y el `.db` local se pierde. Para la demo: `--min-replicas 1`. Para producción: una base de datos gestionada.

## Laboratorio

Trabajas en `agent/graph.py` y `app/main.py`. **Viene resuelto:** los nodos `agent` y `tools`, `ask()`, `agent/chat_graph.py` y `get_graph()` en `app/deps.py`.

### Antes de empezar (2')

```bash
git fetch origin
git stash                 # solo si tenías cambios propios de la Sesión 4
git switch s5-start
pip install -r requirements-dev.txt   # trae LangGraph: sin esto, las pruebas no arrancan
python -m rag.ingest      # vuelve a crear data/index.json en esta rama
pytest tests -q           # lab5 en rojo (7 failed) y lo demás en verde: así se arranca
```

Tu `.env` no cambia: Git no lo toca al cambiar de rama. En Codespaces: abre tu Codespace, `git fetch origin && git switch s5-start` y sigue igual.

| # | Nivel | Qué haces | Prueba / resultado esperado |
|---|---|---|---|
| P1 | — | `POST /agent` en `/docs` (S4): «Me llamo Ana» → «¿Cómo me llamo?» | No sabe: la API no tiene estado |
| P2 | BASE 1 | `ruta()`: `"tools"` si el último mensaje trae `tool_calls`; si no, `END` | `pytest tests/lab5 -k ruta` |
| P3 | BASE 2 | Las 3 aristas de `build_graph()` (dibújalas primero) | `pytest tests/lab5 -k "nodos or herramientas"` → 2 passed |
| P4 | BASE 3 | Si no te pasan checkpointer, `compile()` con `MemorySaver()` | `pytest tests/lab5 -k base` → **4 passed** · `python -m agent.chat_graph --thread ana` |
| P5 | RETO 1 | `make_checkpointer(path)` con `SqliteSaver` | `-k sqlite` · `python -m agent.chat_graph --thread ana --db data/memoria.db`, sal y vuelve a entrar |
| P6 | RETO 2 | `POST /agent` con el grafo y `thread_id` | `pytest tests/lab5 -k reto` → 2 passed |
| P7 | — | Redeploy y prueba la memoria en tu URL | `bash infra/deploy.sh` · mismo `thread_id` dos veces |
| P8 | EXTRA | `ventana()`: resume lo viejo cuando hay más de `MAX_MESSAGES` | `pytest tests/lab5 -k extra` |

## Paso a producción

- `MEMORY_DB` vacía → `MemorySaver`: cada réplica tiene su propia memoria y un reinicio la borra.
- `MEMORY_DB=/tmp/memoria.db` → SQLite dentro del contenedor: sobrevive mientras viva **ese** contenedor.
- Día de la demo: `az containerapp update -n <app> -g <rg> --min-replicas 1` (que no escale a cero).
- `thread_id` lo inventa el cliente (o tu API, si no llega). No es una sesión de usuario ni un secreto: no metas datos personales en él.

## Quiz

5 preguntas al final; una repasa la Sesión 4.

## Reto y tarea

- **Reto:** `python -m agent.chat_graph --thread ana --db data/memoria.db` y prueba tus 3 preguntas de memoria.
- **Tarea (para la tarde, S6):** escribe en `eval/preguntas.json` **15 preguntas** de tus documentos con su fuente esperada: 12 que estén en los documentos y 3 que **no** (deben abstenerse).

## Sigue aprendiendo

- Microsoft · *Generative AI for Beginners*, lección 17: [AI Agents](https://github.com/microsoft/generative-ai-for-beginners/tree/main/17-ai-agents)
- LangGraph · [Persistence (checkpointers)](https://docs.langchain.com/oss/python/langgraph/persistence)
- LangGraph · [Graph API: state, nodes, edges](https://docs.langchain.com/oss/python/langgraph/graph-api)

## Solución

Rama `s5-end`.
