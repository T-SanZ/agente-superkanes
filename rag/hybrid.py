"""EXTRA: búsqueda híbrida = vectorial + palabras clave, fusionadas con Reciprocal Rank Fusion."""
from __future__ import annotations

import re
import unicodedata

from rag.chunker import Chunk
from rag.store import Hit, InMemoryStore


def tokenize(text: str) -> list[str]:
    """minúsculas, sin tildes, solo palabras de 3+ letras (ya viene resuelto)."""
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return [w for w in re.findall(r"[a-z0-9]+", t) if len(w) >= 3]


# ---------- EXTRA 1 ----------
def keyword_search(chunks: list[Chunk], query: str, k: int = 4) -> list[Chunk]:
    """Ordena los chunks por cuántas veces aparecen en ellos las palabras de la consulta.

    Puntaje = suma, para cada palabra de tokenize(query), de su conteo en tokenize(chunk.text).
    Descarta los chunks con puntaje 0. Devuelve los k mejores.
    """
    terms = set(tokenize(query))
    scored = []
    for c in chunks:
        words = tokenize(c.text)
        score = sum(words.count(t) for t in terms)
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:k]]


# ---------- EXTRA 2 ----------
def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Reciprocal Rank Fusion: cada id suma 1/(k + posición) en cada ranking (posición desde 1).

    Devuelve los ids ordenados de mayor a menor puntaje total.
    """
    scores: dict[str, float] = {}
    for ranking in rankings:
        for pos, cid in enumerate(ranking, start=1):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + pos)
    return sorted(scores, key=lambda cid: scores[cid], reverse=True)


def hybrid_search(store: InMemoryStore, vector: list[float], query: str, k: int = 4) -> list[Hit]:
    """Ya viene resuelto: une tus dos funciones."""
    vec_hits = store.search(vector, k=k * 2)
    kw = keyword_search(store.chunks, query, k=k * 2)
    by_id = {h.chunk.id: h for h in vec_hits}
    for c in kw:
        by_id.setdefault(c.id, Hit(c, 0.0))
    fused = rrf([[h.chunk.id for h in vec_hits], [c.id for c in kw]])
    return [by_id[cid] for cid in fused[:k]]
