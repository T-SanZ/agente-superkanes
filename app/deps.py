"""Dependencias de la API (ya vienen resueltas): configuración, cliente y RAG cargados UNA vez.

FastAPI las inyecta con `Depends(...)`. En las pruebas se reemplazan con
`app.dependency_overrides[...]` para no necesitar Azure ni índice real.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fastapi import Depends

from agent.config import Settings
from agent.graph import build_graph, make_checkpointer
from agent.llm import make_client
from obs.langsmith import envolver
from obs.traza import instrumentar
from rag.answer import Answer, answer
from rag.embeddings import AzureEmbedder, Embedder
from rag.store import VectorStore
from rag.stores import open_store, store_kind
from tools.base import Registry
from tools.calendario import PROXIMA_SESION
from tools.documentos import make_buscar_documentos
from tools.festivos import FESTIVOS

INDEX_PATH = Path(os.getenv("INDEX_PATH", "data/index.json"))


@dataclass
class Rag:
    """Todo lo que /chat necesita para responder. Se crea una vez y se reutiliza en cada request."""
    store: VectorStore
    embedder: Embedder
    client: object
    chat_deployment: str
    reasoning_effort: str | None = None

    def ask(self, question: str, k: int = 4) -> Answer:
        return answer(question, self.store, self.embedder, self.client, self.chat_deployment,
                      k=k, reasoning_effort=self.reasoning_effort)


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()


@lru_cache
def get_client():
    """S8: el cliente va instrumentado: cada llamada al modelo queda en la traza de la petición."""
    return instrumentar(envolver(make_client(get_settings())))   # S8 EXTRA: LangSmith si está encendido


@lru_cache
def get_rag() -> Rag:
    """Abre la base vectorial que diga VECTOR_STORE (S7). Sin índice → FileNotFoundError → 503."""
    s = get_settings()
    store = open_store()
    return Rag(store, AzureEmbedder(get_client(), s.embeddings_deployment), get_client(),
               s.chat_deployment, s.reasoning_effort)


@lru_cache
def get_registry() -> Registry:
    """Lab 4: las herramientas del agente. buscar_documentos usa el MISMO índice que /chat."""
    rag = get_rag()
    if os.getenv("DOMINIO", "").strip().lower() == "viajes":     # S9 demo: el asesor de Altura
        from tools.viajes import BUSCAR_PAQUETES, BUSCAR_VUELOS
        return (Registry().add(BUSCAR_VUELOS).add(BUSCAR_PAQUETES).add(FESTIVOS)
                .add(make_buscar_documentos(rag.store, rag.embedder)))
    return (Registry().add(PROXIMA_SESION).add(FESTIVOS)
            .add(make_buscar_documentos(rag.store, rag.embedder)))


# ---------- Lab 5 · memoria ----------
@lru_cache
def get_checkpointer():
    """UNO por proceso: es donde vive la memoria. MEMORY_DB=data/memoria.db → SQLite (RETO 1)."""
    return make_checkpointer(os.getenv("MEMORY_DB") or None)


def get_graph(settings: Settings = Depends(get_settings), client=Depends(get_client),
              registry: Registry = Depends(get_registry), checkpointer=Depends(get_checkpointer)):
    return build_graph(client, settings.chat_deployment, registry, checkpointer,
                       reasoning_effort=settings.reasoning_effort)
