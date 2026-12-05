"""Qué base vectorial usa el agente. Se elige con UNA variable de entorno, sin tocar el código:

    VECTOR_STORE=json      → InMemoryStore (data/index.json)       · S2–S6
    VECTOR_STORE=chroma    → ChromaStore   (data/chroma/)          · S7, lab de todos
    VECTOR_STORE=aisearch  → AISearchStore (Azure AI Search)       · S7, demo del instructor

Esto es el patrón puerto-adaptador: el agente habla con `VectorStore`; el adaptador se cambia aquí.
"""
from __future__ import annotations

import os
from pathlib import Path

KINDS = ("json", "chroma", "aisearch")


def store_kind(kind: str | None = None) -> str:
    k = (kind or os.getenv("VECTOR_STORE") or "json").strip().lower()
    if k not in KINDS:
        raise ValueError(f"VECTOR_STORE={k!r} no existe. Usa uno de: {', '.join(KINDS)}")
    return k


def index_path() -> Path:
    return Path(os.getenv("INDEX_PATH", "data/index.json"))


def chroma_path() -> Path:
    return Path(os.getenv("CHROMA_PATH", "data/chroma"))


def open_store(kind: str | None = None):
    """Abre la base YA indexada. Si no hay índice → FileNotFoundError (la API lo vuelve 503)."""
    k = store_kind(kind)
    if k == "json":
        from rag.store import InMemoryStore
        return InMemoryStore.load(index_path())
    if k == "chroma":
        from rag.chroma_store import ChromaStore
        if not chroma_path().exists():
            raise FileNotFoundError(f"No hay índice en {chroma_path()}. Corre: python -m rag.ingest --store chroma")
        store = ChromaStore(chroma_path())
        if store.count() == 0:
            raise FileNotFoundError(f"El índice {chroma_path()} está vacío. Corre: python -m rag.ingest --store chroma")
        return store
    from rag.aisearch_store import AISearchStore
    return AISearchStore.from_env()


def new_store(kind: str | None = None):
    """Base VACÍA para indexar desde cero (la usa rag.ingest)."""
    k = store_kind(kind)
    if k == "json":
        from rag.store import InMemoryStore
        return InMemoryStore()
    if k == "chroma":
        from rag.chroma_store import ChromaStore
        store = ChromaStore(chroma_path())
        store.reset()
        return store
    from rag.aisearch_store import AISearchStore
    store = AISearchStore.from_env()
    store.reset()
    return store


def where(kind: str | None = None) -> str:
    k = store_kind(kind)
    return {"json": str(index_path()), "chroma": str(chroma_path())}.get(k, "Azure AI Search")
