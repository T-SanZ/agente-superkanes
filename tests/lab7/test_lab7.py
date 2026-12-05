"""Pruebas del Lab 7 · Tu RAG con una base vectorial de verdad. En s7-start fallan a propósito.

    pytest tests/lab7 -k base     # ChromaStore detrás del puerto: add, count, search, persistencia
    pytest tests/lab7 -k reto     # filtro por fuente + comparar JSON vs Chroma con el set fijo
    pytest tests/lab7 -k extra    # /healthz dice qué base usa y cuántos chunks tiene

Sin Azure y sin gastar: embeddings falsos (bolsa de palabras) y el simulador de tests/fake_azure.py.
"""
from __future__ import annotations

import pytest

from rag.chunker import Chunk
from rag.store import InMemoryStore
from tests.lab2.test_lab2 import FakeEmbedder

chromadb = pytest.importorskip("chromadb", reason="Instala las dependencias: pip install -r requirements.txt")

from rag.chroma_store import ChromaStore  # noqa: E402

TEXTOS = [
    ("faq.md", "El error 429 significa que se agotó la cuota de tokens por minuto."),
    ("faq.md", "El error 404 casi siempre es el nombre del deployment mal escrito."),
    ("reglamento.pdf", "La sala de cómputo abre de 8 de la mañana a 5 de la tarde."),
    ("glosario.md", "Un embedding es un vector que representa el significado de un texto."),
]


def chunks():
    return [Chunk(f"c{i}", src, 3 if src.endswith(".pdf") else None, t) for i, (src, t) in enumerate(TEXTOS, 1)]


def llenar(store):
    emb = FakeEmbedder()
    cs = chunks()
    store.add(cs, emb.embed([c.text for c in cs]))
    return store, emb


@pytest.fixture
def chroma(tmp_path):
    return ChromaStore(tmp_path / "chroma")


# ---------------- BASE ----------------
def test_base_add_y_count(chroma):
    llenar(chroma)
    assert chroma.count() == 4


def test_base_reindexar_no_duplica(chroma):
    llenar(chroma)
    llenar(chroma)                       # mismo comando dos veces = mismo índice (R3)
    assert chroma.count() == 4


def test_base_search_devuelve_hits_ordenados(chroma):
    _, emb = llenar(chroma)
    hits = chroma.search(emb.embed(["qué es el error 429 cuota"])[0], k=2)
    assert len(hits) == 2
    assert hits[0].chunk.id == "c1" and hits[0].chunk.source == "faq.md"
    assert hits[0].score >= hits[1].score
    assert 0.0 < hits[0].score <= 1.0001            # score = 1 - distancia coseno


def test_base_misma_respuesta_que_el_json(chroma):
    """El puerto no cambia el resultado: Chroma encuentra lo mismo que el JSON de S2."""
    _, emb = llenar(chroma)
    js, _ = llenar(InMemoryStore())
    q = emb.embed(["horario de la sala de cómputo"])[0]
    a, b = chroma.search(q, k=1), js.search(q, k=1)
    assert a[0].chunk.id == b[0].chunk.id == "c3"   # el primero es el mismo (con empates detrás, HNSW puede ordenar distinto)
    assert abs(a[0].score - b[0].score) < 1e-3      # y con el mismo coseno de S2


def test_base_pagina_y_cita(chroma):
    _, emb = llenar(chroma)
    top = chroma.search(emb.embed(["sala de cómputo abre"])[0], k=1)[0]
    assert top.chunk.page == 3 and top.chunk.citation == "reglamento.pdf, p. 3"
    top = chroma.search(emb.embed(["embedding vector significado"])[0], k=1)[0]
    assert top.chunk.page is None                    # sin página vuelve como None, no como 0


def test_base_vacio_y_k_grande(chroma):
    emb = FakeEmbedder()
    assert chroma.search(emb.embed(["hola"])[0], k=4) == []
    llenar(chroma)
    assert len(chroma.search(emb.embed(["hola"])[0], k=50)) == 4


def test_base_persiste_en_disco(tmp_path):
    _, emb = llenar(ChromaStore(tmp_path / "chroma"))
    otra = ChromaStore(tmp_path / "chroma")         # "reinicio": otro proceso abre la misma carpeta
    assert otra.count() == 4
    assert otra.search(emb.embed(["error 429"])[0], k=1)[0].chunk.id == "c1"


def test_base_el_agente_no_cambia(tmp_path, monkeypatch):
    """Cambiar de base es UNA variable de entorno: open_store elige el adaptador."""
    from rag import stores
    llenar(ChromaStore(tmp_path / "chroma"))
    monkeypatch.setenv("VECTOR_STORE", "chroma")
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    s = stores.open_store()
    assert type(s).__name__ == "ChromaStore" and s.count() == 4
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "no-existe"))
    with pytest.raises(FileNotFoundError):          # sin índice → la API responde 503, no 500
        stores.open_store()


# ---------------- RETO ----------------
def test_reto_filtro_por_fuente(chroma):
    _, emb = llenar(chroma)
    q = emb.embed(["error del deployment y cuota"])[0]
    hits = chroma.search(q, k=4, source="faq.md")
    assert hits and all(h.chunk.source == "faq.md" for h in hits)
    assert chroma.search(q, k=4, source="no-existe.md") == []


def test_reto_comparar_json_vs_chroma(chroma):
    from eval.comparar import comparacion_md, comparar
    from agent.config import Settings
    from agent.llm import make_client
    from tests import fake_azure
    client = make_client(Settings(endpoint=fake_azure.start() + "/openai/v1/", api_key="good",
                                  chat_deployment="chat", embeddings_deployment="embeddings", team_name="t"))
    _, emb = llenar(chroma)
    js, _ = llenar(InMemoryStore())
    preguntas = [{"id": "a", "pregunta": "error 429 cuota", "fuente": "faq.md"},
                 {"id": "b", "pregunta": "quién ganó el mundial", "fuente": None}]
    res = comparar(preguntas, {"json": js, "chroma": chroma}, emb, client, "chat", k=2)
    assert set(res) == {"json", "chroma"}
    assert res["json"]["n"] == res["chroma"]["n"] == 2
    assert res["json"]["hit@k"] == res["chroma"]["hit@k"] == 100.0
    md = comparacion_md(res, "t")
    assert "| json |" in md and "| chroma |" in md and "diferencia" in md


# ---------------- EXTRA ----------------
def test_extra_healthz_reporta_el_store(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setenv("VECTOR_STORE", "chroma")
    monkeypatch.setenv("CHROMA_PATH", str(tmp_path / "chroma"))
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200 and r.json()["store"] == "chroma"

