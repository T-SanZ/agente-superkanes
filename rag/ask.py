"""Pregunta a tus documentos: python -m rag.ask "¿...?" [--k 4] [--chunks]"""
from __future__ import annotations

import argparse

from agent.config import Settings
from agent.llm import make_client
from rag.answer import answer
from rag.embeddings import AzureEmbedder
from rag.ingest import INDEX
from rag.store import InMemoryStore
from rag.stores import KINDS, open_store, store_kind


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Pregúntale a tus documentos")
    p.add_argument("question")
    p.add_argument("--k", type=int, default=4)
    p.add_argument("--chunks", action="store_true", help="muestra el texto de cada chunk recuperado")
    p.add_argument("--index", default=str(INDEX), help="solo json")
    p.add_argument("--store", choices=KINDS, default=None, help="json | chroma | aisearch (por defecto VECTOR_STORE o json)")
    a = p.parse_args(argv)

    s = Settings.from_env()
    client = make_client(s)
    kind = store_kind(a.store)
    store = InMemoryStore.load(a.index) if kind == "json" else open_store(kind)
    result = answer(a.question, store, AzureEmbedder(client, s.embeddings_deployment), client,
                    s.chat_deployment, k=a.k, reasoning_effort=s.reasoning_effort)
    print(f"[{kind}]", result.text, "\n\nRecuperado (no citado):" if result.abstained else "\n\nFuentes:")
    for i, h in enumerate(result.hits, start=1):
        print(f"  [{i}] {h.chunk.citation} · similitud {h.score:.3f}")
        if a.chunks:
            print("      " + h.chunk.text[:300].replace("\n", " ") + "…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
