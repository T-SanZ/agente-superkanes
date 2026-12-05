"""RETO: ¿qué tamaño de chunk recupera mejor?  python -m rag.compare --sizes 300 1200

Usa las preguntas de data/preguntas.json: [{"pregunta": "...", "fuente": "archivo.md"}, ...]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from rag.chunker import chunk_documents
from rag.embeddings import Embedder
from rag.loader import load_documents
from rag.store import InMemoryStore, VectorStore


# ---------- RETO ----------
def hit_rate(store: VectorStore, embedder: Embedder, questions: list[dict], k: int = 3) -> float:
    """Fracción de preguntas cuya `fuente` esperada aparece entre los k primeros resultados.

    Cada pregunta es {"pregunta": str, "fuente": str}. Compara contra `hit.chunk.source`.
    Con 0 preguntas devuelve 0.0.
    """
    if not questions:
        return 0.0
    vectors = embedder.embed([q["pregunta"] for q in questions])
    ok = 0
    for q, v in zip(questions, vectors):
        sources = {h.chunk.source for h in store.search(v, k=k)}
        ok += q["fuente"] in sources
    return ok / len(questions)


def build_store(folders: list[str], embedder: Embedder, size: int, overlap: int) -> InMemoryStore:
    docs = [d for f in folders if Path(f).is_dir() for d in load_documents(f)]
    chunks = chunk_documents(docs, size, overlap)
    store = InMemoryStore()
    store.add(chunks, embedder.embed([c.text for c in chunks]))
    return store


def main(argv: list[str] | None = None) -> int:
    from agent.config import Settings
    from agent.llm import make_client
    from rag.embeddings import AzureEmbedder

    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=[300, 1200])
    p.add_argument("--k", type=int, default=3)
    p.add_argument("--questions", default="data/preguntas.json")
    p.add_argument("folders", nargs="*", default=["data/corpus-ejemplo", "data/equipo"])
    a = p.parse_args(argv)
    s = Settings.from_env()
    embedder = AzureEmbedder(make_client(s), s.embeddings_deployment)
    questions = json.loads(Path(a.questions).read_text(encoding="utf-8"))
    for size in a.sizes:
        store = build_store(a.folders, embedder, size, overlap=size // 8)
        print(f"size={size:5d} · chunks={store.count():4d} · hit@{a.k} = {hit_rate(store, embedder, questions, a.k):.0%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
