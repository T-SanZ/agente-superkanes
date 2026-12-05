"""Pruebas del Lab 2 · RAG. En s2-start fallan a propósito; tu trabajo es ponerlas en verde.

    pytest tests/lab2 -k base     # nivel BASE
    pytest tests/lab2 -k reto     # nivel RETO
    pytest tests/lab2 -k extra    # nivel EXTRA

No necesitan cuenta de Azure: usan un embedder falso y el simulador del modelo.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from agent.config import Settings
from agent.llm import make_client
from rag.answer import NOT_FOUND, answer, build_user_message
from rag.chunker import Chunk, chunk_documents, chunk_text
from rag.compare import hit_rate
from rag.embeddings import cosine
from rag.hybrid import keyword_search, rrf, tokenize
from rag.loader import load_documents
from rag.store import Hit, InMemoryStore
from tests import fake_azure

CORPUS = Path(__file__).resolve().parents[2] / "data" / "corpus-ejemplo"


class FakeEmbedder:
    """Bolsa de palabras con hashing: textos con palabras en común quedan cerca."""

    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * 1024
            for w in tokenize(t):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 1024] += 1.0
            out.append(v)
        return out


def chunk(cid, text, source="a.md"):
    return Chunk(id=cid, source=source, page=None, text=text)


# ---------------- BASE ----------------
def test_base_chunk_size_and_overlap():
    text = "abcdefghij" * 10  # 100 caracteres
    parts = chunk_text(text, size=40, overlap=10)
    assert all(len(p) <= 40 for p in parts)
    assert parts[0] == text[:40]
    assert parts[1].startswith(text[30:40])           # 10 caracteres de solapamiento
    assert parts[-1].endswith(text[-5:])               # no se pierde el final
    assert len(parts) == 3


def test_base_chunk_edge_cases():
    assert chunk_text("", 100, 10) == []
    assert chunk_text("hola", 100, 10) == ["hola"]
    with pytest.raises(ValueError):
        chunk_text("hola", 10, 10)


def test_base_cosine():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([1, 1], [2, 2]) == pytest.approx(1.0)
    assert cosine([1, 0], [-1, 0]) == pytest.approx(-1.0)
    assert cosine([0, 0], [1, 1]) == 0.0
    assert cosine([3, 4], [4, 3]) == pytest.approx(24 / 25)


def test_base_search_returns_top_k_in_order():
    store = InMemoryStore()
    store.add([chunk("x", "x"), chunk("y", "y"), chunk("z", "z")], [[1, 0], [0.7, 0.7], [0, 1]])
    hits = store.search([1, 0.1], k=2)
    assert [h.chunk.id for h in hits] == ["x", "y"]
    assert hits[0].score >= hits[1].score
    assert all(isinstance(h, Hit) for h in hits)


def test_base_user_message_numbers_sources_and_cites():
    hits = [Hit(Chunk("1", "reglamento.pdf", 3, "El horario es de 8 a 5."), 0.9),
            Hit(Chunk("2", "faq.md", None, "No hay clases el domingo."), 0.8)]
    msg = build_user_message("¿Cuál es el horario?", hits)
    assert "[1] (reglamento.pdf, p. 3)" in msg
    assert "[2] (faq.md)" in msg
    assert "El horario es de 8 a 5." in msg
    assert msg.rstrip().endswith("PREGUNTA: ¿Cuál es el horario?")
    assert msg.index("[1]") < msg.index("[2]") < msg.index("PREGUNTA")


def test_base_end_to_end_on_course_corpus():
    url = fake_azure.start()
    client = make_client(Settings(endpoint=url + "/openai/v1/", api_key="good", chat_deployment="chat",
                                  embeddings_deployment="embeddings", team_name="test"))
    emb = FakeEmbedder()
    chunks = chunk_documents(load_documents(CORPUS), size=400, overlap=50)
    store = InMemoryStore()
    store.add(chunks, emb.embed([c.text for c in chunks]))
    result = answer("error 429 cuota limite tokens por minuto TPM", store, emb, client, "chat", k=3)
    assert result.hits[0].chunk.source == "faq-tecnica.md"
    assert "PREGUNTA:" in result.text   # el simulador hace eco: el prompt llegó armado
    assert answer("x", InMemoryStore(), emb, client, "chat").text == NOT_FOUND


# ---------------- RETO ----------------
def test_reto_hit_rate():
    emb = FakeEmbedder()
    store = InMemoryStore()
    chunks = [chunk("1", "horario de clases lunes", "horario.md"), chunk("2", "precio matricula pago", "pagos.md")]
    store.add(chunks, emb.embed([c.text for c in chunks]))
    qs = [{"pregunta": "horario de clases", "fuente": "horario.md"},
          {"pregunta": "pago de matricula", "fuente": "pagos.md"},
          {"pregunta": "horario de clases", "fuente": "otro.md"}]
    assert hit_rate(store, emb, qs, k=1) == pytest.approx(2 / 3)
    assert hit_rate(store, emb, [], k=1) == 0.0


# ---------------- EXTRA ----------------
def test_extra_keyword_search():
    cs = [chunk("a", "El error 429 indica cuota agotada. Cuota, cuota."), chunk("b", "Embeddings y vectores"),
          chunk("c", "La cuota se sube en Foundry")]
    got = keyword_search(cs, "¿qué es la cuota?", k=5)
    assert [c.id for c in got] == ["a", "c"]


def test_extra_rrf():
    fused = rrf([["a", "b", "c"], ["c", "a"]], k=60)
    assert fused[0] == "a"
    assert set(fused) == {"a", "b", "c"}
    assert fused.index("c") < fused.index("b")
