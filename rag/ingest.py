"""Ingesta: python -m rag.ingest [carpetas...] [--size 800] [--overlap 100] [--store json|chroma|aisearch]

Por defecto lee data/corpus-ejemplo y data/equipo. Dónde guarda lo decide --store (o VECTOR_STORE):
json → data/index.json · chroma → data/chroma/ · aisearch → el índice de Azure AI Search.
Reindexar es el MISMO comando: borra y vuelve a crear (R3 de la rúbrica: reproducible).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from agent.config import Settings
from agent.llm import make_client
from rag.chunker import chunk_documents
from rag.embeddings import AzureEmbedder
from rag.loader import load_documents
from rag.store import InMemoryStore
from rag.stores import KINDS, new_store, store_kind, where

INDEX = Path("data/index.json")
PRICE_PER_MILLION = 0.02  # text-embedding-3-small, Global Standard (azurespeed.com, consultado 13-nov-2026)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Indexa documentos para el RAG")
    p.add_argument("folders", nargs="*", default=["data/corpus-ejemplo", "data/equipo"])
    p.add_argument("--size", type=int, default=800)
    p.add_argument("--overlap", type=int, default=100)
    p.add_argument("--out", default=None, help="solo json: ruta del índice (por defecto data/index.json)")
    p.add_argument("--store", choices=KINDS, default=None, help="json | chroma | aisearch (por defecto VECTOR_STORE o json)")
    a = p.parse_args(argv)

    docs = []
    for folder in a.folders:
        if Path(folder).is_dir():
            found = load_documents(folder)
            print(f"{folder}: {len(found)} documentos/páginas con texto")
            docs.extend(found)
    if not docs:
        print("No encontré documentos. Pon tus PDF, .txt o .md en data/equipo/")
        return 1
    chunks = chunk_documents(docs, a.size, a.overlap)
    s = Settings.from_env()
    embedder = AzureEmbedder(make_client(s), s.embeddings_deployment)
    kind = store_kind(a.store)
    store = InMemoryStore() if kind == "json" else new_store(kind)
    store.add(chunks, embedder.embed([c.text for c in chunks]))
    if kind == "json":
        out = a.out or str(INDEX)
        store.save(out)
    else:
        out = where(kind)
    cost = embedder.tokens / 1_000_000 * PRICE_PER_MILLION
    print(f"Listo [{kind}]: {store.count()} chunks (size={a.size}, overlap={a.overlap}) → {out}")
    print(f"Tokens de embeddings: {embedder.tokens} · costo aprox. US${cost:.5f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
