"""Lab 5 · Tu agente como grafo con memoria (LangGraph) — SOLUCIÓN (rama s5-end).

Es el MISMO loop de la Sesión 4, dibujado:

    START ─► agent ──¿pidió herramientas?── sí ─► tools ─┐
               ▲            │ no                         │
               │            ▼                            │
               │           END                           │
               └─────────────────────────────────────────┘

- El ESTADO es la lista de mensajes (+ un resumen). Cada nodo devuelve lo que AGREGA.
- La MEMORIA la da el checkpointer: guarda el estado al final de cada paso, por `thread_id`.
  Mismo thread_id = misma conversación. Otro thread_id = otra persona.
- `buscar_documentos` es una herramienta: el agente decide cuándo buscar (Sesión 4).

Niveles:
  BASE   ruta() + los nodos y las aristas en build_graph() + MemorySaver y thread_id
  RETO   make_checkpointer(): SqliteSaver (sobrevive a un reinicio) + thread_id en POST /agent
  EXTRA  ventana(): si el historial es largo, resume lo viejo y manda solo lo reciente
"""
from __future__ import annotations

import operator
import sqlite3
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from agent.tool_loop import system_prompt
from tools.base import Registry

MAX_MESSAGES = 12      # EXTRA: más de esto y se resume lo viejo
KEEP_RECENT = 6        # EXTRA: lo que se manda tal cual


class State(TypedDict):
    messages: Annotated[list[dict], operator.add]   # el reducer SUMA: cada nodo devuelve solo lo nuevo
    resumen: str                                    # EXTRA: sin reducer, el último valor gana


# ---------- BASE 1 · ¿a dónde voy después de `agent`? ----------
def ruta(state: State) -> str:
    last = state["messages"][-1]
    return "tools" if last.get("tool_calls") else END


# ---------- EXTRA · ventana + resumen ----------
def ventana(state: State, client, deployment: str) -> tuple[list[dict], str]:
    """Devuelve (mensajes a mandar, resumen). Si hay más de MAX_MESSAGES, resume los viejos."""
    msgs, resumen = state["messages"], state.get("resumen", "")
    if len(msgs) <= MAX_MESSAGES:
        return msgs, resumen
    corte = len(msgs) - KEEP_RECENT
    while corte > 0 and msgs[corte]["role"] == "tool":   # no partir un par tool_calls → tool
        corte -= 1
    viejos = "\n".join(f"{m['role']}: {m.get('content') or ''}" for m in msgs[:corte])
    r = client.chat.completions.create(model=deployment, max_completion_tokens=300, messages=[
        {"role": "system", "content": "Resume en máximo 5 líneas los datos del usuario y lo acordado. Solo hechos."},
        {"role": "user", "content": (resumen + "\n" + viejos).strip()}])
    return msgs[corte:], r.choices[0].message.content or resumen


# ---------- BASE 2 · el grafo ----------
def build_graph(client, deployment: str, registry: Registry, checkpointer=None,
                reasoning_effort: str | None = None):
    extra = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}

    def agent(state: State) -> dict:
        recientes, resumen = ventana(state, client, deployment)
        system = system_prompt() + (f"\n\nLo que sabes de conversaciones anteriores:\n{resumen}" if resumen else "")
        r = client.chat.completions.create(model=deployment, max_completion_tokens=800, tools=registry.schemas(),
                                           messages=[{"role": "system", "content": system}, *recientes], **extra)
        msg = r.choices[0].message
        out = {"role": "assistant", "content": msg.content or ""}
        if msg.tool_calls:
            out["tool_calls"] = [{"id": c.id, "type": "function",
                                  "function": {"name": c.function.name, "arguments": c.function.arguments}}
                                 for c in msg.tool_calls]
        return {"messages": [out], "resumen": resumen}

    def tools(state: State) -> dict:
        calls = state["messages"][-1]["tool_calls"]
        return {"messages": [{"role": "tool", "tool_call_id": c["id"],
                              "content": registry.execute(c["function"]["name"], c["function"]["arguments"])}
                             for c in calls]}

    g = StateGraph(State)
    g.add_node("agent", agent)
    g.add_node("tools", tools)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", ruta, ["tools", END])
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=checkpointer if checkpointer is not None else MemorySaver())


def ask(graph, question: str, thread_id: str) -> str:
    """Una pregunta en una conversación: solo mandas lo NUEVO; el checkpointer trae el resto."""
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10}
    state = graph.invoke({"messages": [{"role": "user", "content": question}]}, config)
    return state["messages"][-1]["content"]


# ---------- RETO 1 · memoria que sobrevive a un reinicio ----------
def make_checkpointer(path: str | None = None):
    """Sin path: MemorySaver (se pierde al reiniciar). Con path: SqliteSaver en ese archivo."""
    if not path:
        return MemorySaver()
    from langgraph.checkpoint.sqlite import SqliteSaver
    return SqliteSaver(sqlite3.connect(path, check_same_thread=False))
