"""Pruebas del Lab 5 · Tu agente recuerda (LangGraph). En s5-start fallan a propósito.

    pytest tests/lab5 -k base     # el grafo y la memoria por thread_id
    pytest tests/lab5 -k reto     # SQLite (sobrevive a un reinicio) y thread_id en POST /agent
    pytest tests/lab5 -k extra    # resumen del historial largo

Sin Azure ni internet: el modelo es el simulador (tests/fake_azure.py).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END

import agent.graph as G
from agent.config import Settings
from agent.llm import make_client
from app.deps import get_checkpointer, get_client, get_registry, get_settings
from app.main import app
from tests import fake_azure, fake_holidays
from tools.base import Registry
from tools.calendario import PROXIMA_SESION
from tools.festivos import FESTIVOS


@pytest.fixture(scope="module")
def azure_url():
    return fake_azure.start()


@pytest.fixture(autouse=True)
def fake_api(monkeypatch):
    monkeypatch.setenv("HOLIDAYS_API_URL", fake_holidays.start())


def settings(url):
    return Settings(endpoint=url + "/openai/v1/", api_key="good", chat_deployment="chat",
                    embeddings_deployment="embeddings", team_name="equipo-test")


def registry():
    return Registry().add(PROXIMA_SESION).add(FESTIVOS)


def graph(url, checkpointer=None):
    return G.build_graph(make_client(settings(url)), "chat", registry(), checkpointer or MemorySaver())


def cfg(t):
    return {"configurable": {"thread_id": t}}


# ---------------- BASE ----------------
def test_base_ruta():
    assert G.ruta({"messages": [{"role": "assistant", "content": "hola"}]}) == END
    assert G.ruta({"messages": [{"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]}]}) == "tools"


def test_base_grafo_tiene_sus_nodos(azure_url):
    nodes = set(graph(azure_url).get_graph().nodes)
    assert {"agent", "tools"} <= nodes


def test_base_grafo_usa_herramientas(azure_url):
    g = graph(azure_url)
    answer = G.ask(g, "¿El 8 de diciembre es festivo?", "t1")
    roles = [m["role"] for m in g.get_state(cfg("t1")).values["messages"]]
    assert roles == ["user", "assistant", "tool", "assistant"]     # agent → tools → agent
    assert "Inmaculada" in answer


def test_base_memoria_por_thread(azure_url):
    g = G.build_graph(make_client(settings(azure_url)), "chat", registry())   # sin checkpointer: BASE 3
    G.ask(g, "Me llamo Ana", "ana")
    G.ask(g, "¿Cómo me llamo?", "ana")
    G.ask(g, "Hola", "luis")
    ana = g.get_state(cfg("ana")).values["messages"]
    assert [m["content"] for m in ana if m["role"] == "user"] == ["Me llamo Ana", "¿Cómo me llamo?"]
    assert len(g.get_state(cfg("luis")).values["messages"]) == 2   # otro thread, otra conversación


# ---------------- RETO ----------------
def test_reto_sqlite_sobrevive_al_reinicio(azure_url, tmp_path):
    db = str(tmp_path / "memoria.db")
    G.ask(graph(azure_url, G.make_checkpointer(db)), "Me llamo Ana", "ana")
    otro_proceso = graph(azure_url, G.make_checkpointer(db))         # como si el contenedor reiniciara
    assert len(otro_proceso.get_state(cfg("ana")).values["messages"]) == 2


def test_reto_agent_endpoint_con_thread(azure_url):
    app.dependency_overrides[get_settings] = lambda: settings(azure_url)
    app.dependency_overrides[get_client] = lambda: make_client(settings(azure_url))
    app.dependency_overrides[get_registry] = registry
    cp = MemorySaver()
    app.dependency_overrides[get_checkpointer] = lambda: cp
    try:
        api = TestClient(app)
        a = api.post("/agent", json={"question": "Me llamo Ana", "thread_id": "ana-1"}).json()
        assert a["thread_id"] == "ana-1"
        api.post("/agent", json={"question": "¿Cómo me llamo?", "thread_id": "ana-1"})
        assert len(cp.get_tuple(cfg("ana-1")).checkpoint["channel_values"]["messages"]) == 4
        nuevo = api.post("/agent", json={"question": "Hola"}).json()
        assert nuevo["thread_id"] and nuevo["thread_id"] != "ana-1"
        assert api.post("/agent", json={"question": "hola", "thread_id": "no válido!"}).status_code == 422
    finally:
        app.dependency_overrides.clear()


# ---------------- EXTRA ----------------
def test_extra_resumen_del_historial(azure_url, monkeypatch):
    monkeypatch.setattr(G, "MAX_MESSAGES", 4)
    monkeypatch.setattr(G, "KEEP_RECENT", 2)
    g = graph(azure_url)
    for q in ["Me llamo Ana", "Estudio ingeniería", "Vivo en Popayán"]:
        G.ask(g, q, "larga")
    state = g.get_state(cfg("larga")).values
    assert state["resumen"]                              # se resumió lo viejo
    assert len(state["messages"]) == 6                   # el estado guarda todo…
    recientes, _ = G.ventana(state, make_client(settings(azure_url)), "chat")
    assert len(recientes) <= 3                           # …pero al modelo solo va lo reciente
