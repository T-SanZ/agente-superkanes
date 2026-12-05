"""Base vectorial detrás de un puerto (`VectorStore`).

`InMemoryStore` vive en memoria y se guarda en un JSON (S2). En la Sesión 7 llegan
`ChromaStore` (rag/chroma_store.py) y `AISearchStore` (rag/aisearch_store.py) por el MISMO
puerto: el resto del código no cambia. Cuál se usa lo decide rag/stores.py (VECTOR_STORE).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from rag.chunker import Chunk
from rag.embeddings import cosine


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float


class VectorStore(Protocol):
    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...
    def search(self, vector: list[float], k: int = 4, source: str | None = None) -> list[Hit]: ...
    def count(self) -> int: ...


class InMemoryStore:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self.vectors: list[list[float]] = []

    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("cada chunk necesita su vector")
        self.chunks.extend(chunks)
        self.vectors.extend(vectors)

    def count(self) -> int:
        return len(self.chunks)

    # ---------- BASE 3 ----------
    def search(self, vector: list[float], k: int = 4, source: str | None = None) -> list[Hit]:
        """Devuelve los k chunks más parecidos a `vector`, del más al menos parecido.

        Calcula `cosine(vector, v)` contra cada vector guardado, ordena de mayor a menor
        y devuelve los primeros k como objetos `Hit(chunk, score)`.
        """
        scored = [Hit(c, cosine(vector, v)) for c, v in zip(self.chunks, self.vectors)
                  if source is None or c.source == source]  # S7: filtro por fuente
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:k]

    # ---------- persistencia (ya viene resuelta) ----------
    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        data = [{"chunk": asdict(c), "vector": v} for c, v in zip(self.chunks, self.vectors)]
        Path(path).write_text(json.dumps(data), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "InMemoryStore":
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"No hay índice en {p}. Corre primero: python -m rag.ingest")
        store = cls()
        for row in json.loads(p.read_text(encoding="utf-8")):
            store.add([Chunk(**row["chunk"])], [row["vector"]])
        return store
