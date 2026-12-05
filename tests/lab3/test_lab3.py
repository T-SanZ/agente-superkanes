"""Pruebas del Lab 3 · Tu RAG como API. En s3-start fallan a propósito; tu trabajo es ponerlas en verde.

    pytest tests/lab3 -k base     # nivel BASE
    pytest tests/lab3 -k reto     # nivel RETO
    pytest tests/lab3 -k extra    # nivel EXTRA

No necesitan Azure ni índice real: reemplazan las dependencias de la API con un RAG falso
y el simulador del modelo (`app.dependency_overrides`).
"""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agent.config import Settings
from agent.llm import make_client
from app.deps import Rag, get_rag, get_settings
from app.main import app
from rag.answer import NOT_FOUND
from rag.chunker import Chunk
from rag.store import InMemoryStore
from tests import fake_azure
from tests.lab2.test_lab2 import FakeEmbedder


@pytest.fixture(scope="module")
def azure_url():
    return fake_azure.start()


def settings_for(url: str, deployment: str = "chat", key: str = "good") -> Settings:
    return Settings(endpoint=url + "/openai/v1/", api_key=key, chat_deployment=deployment,
                    embeddings_deployment="embeddings", team_name="equipo-test")


def make_rag(client) -> Rag:
    emb = FakeEmbedder()
    chunks = [Chunk("1", "faq.md", None, "El error 429 significa cuota agotada de tokens por minuto."),
              Chunk("2", "reglamento.pdf", 3, "El horario de atención es de 8 a 5.")]
    store = InMemoryStore()
    store.add(chunks, emb.embed([c.text for c in chunks]))
    return Rag(store, emb, client, "chat")


class AbstainingClient:
    """Cliente falso que imita al modelo cuando se abstiene pero igual cita (la falla B-09)."""

    def __init__(self):
        msg = SimpleNamespace(content=NOT_FOUND + " [1][2]")
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5)
        resp = SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=usage)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: resp))


@pytest.fixture
def api(azure_url):
    app.dependency_overrides[get_rag] = lambda: make_rag(make_client(settings_for(azure_url)))
    app.dependency_overrides[get_settings] = lambda: settings_for(azure_url)
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


# ---------------- BASE ----------------
def test_base_chat_answers(api):
    r = api.post("/chat", json={"question": "¿Qué es el error 429?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert isinstance(body["answer"], str) and body["answer"]
    assert "PREGUNTA: ¿Qué es el error 429?" in body["answer"]  # el simulador hace eco: el RAG armó el prompt


def test_base_chat_validates_input(api):
    assert api.post("/chat", json={"question": ""}).status_code == 422
    assert api.post("/chat", json={}).status_code == 422
    assert api.post("/chat", json={"question": "x" * 1001}).status_code == 422
    assert api.post("/chat", json={"question": "hola", "k": 0}).status_code == 422
    assert api.post("/chat", json={"question": "hola", "k": 11}).status_code == 422
    assert api.post("/chat", json={"question": "hola", "k": 2}).status_code == 200


def test_base_chat_without_index_is_503(api):
    def no_index():
        raise FileNotFoundError("No hay índice en data/index.json")
    app.dependency_overrides[get_rag] = no_index
    r = api.post("/chat", json={"question": "hola"})
    assert r.status_code == 503, r.text
    assert "rag.ingest" in r.json()["detail"]


def test_base_chat_is_stateless(api):
    """Dos requests seguidos no comparten memoria: cada uno llega con UNA sola pregunta."""
    a = api.post("/chat", json={"question": "primera"}).json()["answer"]
    b = api.post("/chat", json={"question": "segunda"}).json()["answer"]
    assert a.startswith("eco[1]") and b.startswith("eco[1]")


# ---------------- RETO ----------------
def test_reto_sources_in_json(api):
    r = api.post("/chat", json={"question": "error 429 cuota tokens", "k": 2})
    sources = r.json()["sources"]
    assert [s["n"] for s in sources] == [1, 2]
    assert sources[0]["source"] == "faq.md" and sources[0]["page"] is None
    assert {s["source"] for s in sources} == {"faq.md", "reglamento.pdf"}
    assert all(isinstance(s["score"], float) for s in sources)
    assert sources[0]["score"] >= sources[1]["score"]


def test_reto_abstention_has_no_sources(api):
    app.dependency_overrides[get_rag] = lambda: make_rag(AbstainingClient())
    body = api.post("/chat", json={"question": "¿Quién ganó el mundial?"}).json()
    assert body["answer"] == NOT_FOUND          # sin [1][2] (B-09)
    assert body["sources"] == []


def test_reto_healthz_deep_ok(api):
    shallow = api.get("/healthz")
    assert shallow.status_code == 200 and "model" not in shallow.json()
    r = api.get("/healthz", params={"deep": "true"})
    assert r.status_code == 200, r.text
    assert r.json()["model"] == "ok" and r.json()["team"] == "equipo-test"


@pytest.mark.parametrize("deployment,key", [("missing", "good"), ("chat", "bad")])
def test_reto_healthz_deep_detects_broken_model(api, azure_url, deployment, key):
    app.dependency_overrides[get_settings] = lambda: settings_for(azure_url, deployment, key)
    r = api.get("/healthz", params={"deep": "true"})
    assert r.status_code == 503
    assert r.json()["status"] == "degraded" and r.json()["model"].startswith("error")


# ---------------- EXTRA ----------------
def test_extra_request_id_header(api):
    r = api.get("/healthz")
    assert len(r.headers.get("X-Request-ID", "")) >= 8
    r = api.get("/healthz", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"


def test_extra_one_json_log_line_per_request(api, caplog):
    with caplog.at_level(logging.INFO, logger="lumen.access"):
        api.post("/chat", json={"question": "hola"}, headers={"X-Request-ID": "rid-1"})
    lines = [json.loads(r.getMessage()) for r in caplog.records if r.name == "lumen.access"]
    assert len(lines) == 1
    line = lines[0]
    assert line["rid"] == "rid-1" and line["path"] == "/chat" and line["status"] == 200
    assert line["method"] == "POST" and isinstance(line["ms"], float)
