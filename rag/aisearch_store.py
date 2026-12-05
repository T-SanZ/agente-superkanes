"""S7 · Azure AI Search por el MISMO puerto `VectorStore`. Demo del instructor (tier Free).

Variables (.env):  AI_SEARCH_ENDPOINT=https://<servicio>.search.windows.net
                   AI_SEARCH_KEY=<admin key>          AI_SEARCH_INDEX=lumen-instructor

Usa la API REST (httpx, ya instalado): no agrega dependencias. Tier Free: 1 servicio por
suscripción, 3 índices, 50 MB (learn.microsoft.com, consultado el 27-nov-2026).
"""
from __future__ import annotations

import base64
import os

import httpx

from rag.chunker import Chunk
from rag.store import Hit

API_VERSION = "2024-07-01"


def _key(chunk_id: str) -> str:
    """Las llaves de AI Search solo aceptan letras, números, _ - =: se codifican en base64 url."""
    return base64.urlsafe_b64encode(chunk_id.encode()).decode()


def _quote(s: str) -> str:
    return s.replace("'", "''")


class AISearchStore:
    def __init__(self, endpoint: str, key: str, index: str, http: httpx.Client | None = None) -> None:
        self.index = index
        self.http = http or httpx.Client(base_url=endpoint.rstrip("/"), timeout=30,
                                         headers={"api-key": key, "Content-Type": "application/json"})
        self._exists: bool | None = None

    @classmethod
    def from_env(cls) -> "AISearchStore":
        endpoint, key = os.getenv("AI_SEARCH_ENDPOINT", ""), os.getenv("AI_SEARCH_KEY", "")
        if not endpoint or not key:
            raise FileNotFoundError("Falta AI_SEARCH_ENDPOINT o AI_SEARCH_KEY en el .env")
        return cls(endpoint, key, os.getenv("AI_SEARCH_INDEX", "lumen"))

    def _url(self, path: str = "") -> str:
        return f"/indexes/{self.index}{path}?api-version={API_VERSION}"

    def _create(self, dims: int) -> None:
        schema = {
            "name": self.index,
            "fields": [
                {"name": "id", "type": "Edm.String", "key": True, "filterable": True},
                {"name": "chunk_id", "type": "Edm.String", "retrievable": True},
                {"name": "source", "type": "Edm.String", "filterable": True},
                {"name": "page", "type": "Edm.Int32"},
                {"name": "text", "type": "Edm.String", "searchable": True},
                {"name": "vector", "type": "Collection(Edm.Single)", "searchable": True,
                 "dimensions": dims, "vectorSearchProfile": "p"},
            ],
            "vectorSearch": {
                "algorithms": [{"name": "h", "kind": "hnsw", "hnswParameters": {"metric": "cosine"}}],
                "profiles": [{"name": "p", "algorithm": "h"}],
            },
        }
        self.http.put(self._url(), json=schema).raise_for_status()
        self._exists = True

    def reset(self) -> None:
        r = self.http.delete(self._url())
        if r.status_code not in (204, 404):
            r.raise_for_status()
        self._exists = False

    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("cada chunk necesita su vector")
        if not chunks:
            return
        if not self._exists:
            self._create(len(vectors[0]))
        docs = [{"@search.action": "mergeOrUpload", "id": _key(c.id), "chunk_id": c.id, "source": c.source,
                 "page": c.page or 0, "text": c.text, "vector": v} for c, v in zip(chunks, vectors)]
        for i in range(0, len(docs), 500):
            self.http.post(self._url("/docs/index"), json={"value": docs[i:i + 500]}).raise_for_status()

    def count(self) -> int:
        r = self.http.get(self._url("/docs/$count"))
        if r.status_code == 404:
            return 0
        r.raise_for_status()
        return int(r.text.strip().lstrip("﻿"))

    def search(self, vector: list[float], k: int = 4, source: str | None = None) -> list[Hit]:
        body = {"select": "chunk_id,source,page,text", "top": k,
                "vectorQueries": [{"kind": "vector", "vector": vector, "fields": "vector", "k": k}]}
        if source:
            body["filter"] = f"source eq '{_quote(source)}'"
        r = self.http.post(self._url("/docs/search"), json=body)
        r.raise_for_status()
        hits = []
        for d in r.json().get("value", []):
            # cosine en AI Search: @search.score = 1 / (1 + (1 - coseno)) → coseno = 2 - 1/score
            score = d["@search.score"]
            cos = 2 - 1 / score if score else 0.0
            hits.append(Hit(Chunk(d["chunk_id"], d["source"], d.get("page") or None, d["text"]), cos))
        return hits
