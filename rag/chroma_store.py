"""Lab 7 · Chroma: una base vectorial de verdad detrás del MISMO puerto `VectorStore`.

Lo que cambia frente a `InMemoryStore` (JSON):
- Persiste en disco por sí sola (carpeta data/chroma/): no hay que cargar todo a memoria al arrancar.
- Busca con un índice HNSW (aproximado): no compara la pregunta contra TODOS los vectores.
- Filtra por metadatos (`where`): por ejemplo, solo chunks de un documento.

Lo que NO cambia: el agente, /chat, /agent y las herramientas. Solo cambia el adaptador.
Guía: docs/lab7.md
"""
from __future__ import annotations

from pathlib import Path

from rag.chunker import Chunk
from rag.store import Hit

COLLECTION = "lumen"


def _client(path: str | Path | None):
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    settings = ChromaSettings(anonymized_telemetry=False)
    if path is None:  # en memoria: para las pruebas
        return chromadb.EphemeralClient(settings=settings)
    Path(path).mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path), settings=settings)


class ChromaStore:
    """Adaptador de Chroma. `path=None` → en memoria (pruebas); `path="data/chroma"` → en disco."""

    def __init__(self, path: str | Path | None = None, collection: str = COLLECTION) -> None:
        self.client = _client(path)
        # cosine: la distancia que devuelve Chroma es 1 - similitud coseno (la misma de S2)
        self.col = self.client.get_or_create_collection(collection, metadata={"hnsw:space": "cosine"})

    # ---------- BASE 1 ----------
    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        """Guarda cada chunk con su vector. Reindexar no debe duplicar: usa `upsert`.

        - ids: el `chunk.id`
        - embeddings: los vectores
        - documents: el texto del chunk
        - metadatas: {"source": ..., "page": ...}  ← Chroma NO acepta None: usa 0 si no hay página
        """
        if len(chunks) != len(vectors):
            raise ValueError("cada chunk necesita su vector")
        if not chunks:
            return
        self.col.upsert(
            ids=[c.id for c in chunks],
            embeddings=vectors,
            documents=[c.text for c in chunks],
            metadatas=[{"source": c.source, "page": c.page or 0} for c in chunks],
        )

    # ---------- BASE 2 ----------
    def count(self) -> int:
        """Cuántos chunks hay en la colección."""
        return self.col.count()

    # ---------- BASE 3 (RETO 1: el filtro `source`) ----------
    def search(self, vector: list[float], k: int = 4, source: str | None = None) -> list[Hit]:
        """Los k chunks más parecidos, del más al menos parecido, como `Hit(chunk, score)`.

        - `self.col.query(query_embeddings=[vector], n_results=k, where=...)`
        - score = 1 - distancia (así 1.0 es idéntico, igual que en S2)
        - Colección vacía → []. Pide como máximo `count()` resultados.
        - RETO 1: si llega `source`, filtra con where={"source": source}.
        """
        n = min(k, self.count())
        if n == 0:
            return []
        where = {"source": source} if source else None
        r = self.col.query(query_embeddings=[vector], n_results=n, where=where,
                           include=["documents", "metadatas", "distances"])
        hits = []
        for cid, text, meta, dist in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0]):
            chunk = Chunk(id=cid, source=meta["source"], page=meta.get("page") or None, text=text)
            hits.append(Hit(chunk, 1.0 - float(dist)))
        return hits

    def reset(self) -> None:
        """Borra la colección y la crea vacía (para reindexar desde cero)."""
        name = self.col.name
        self.client.delete_collection(name)
        self.col = self.client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})
