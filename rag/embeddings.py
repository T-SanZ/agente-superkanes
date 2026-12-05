"""Embeddings: convertir texto en vectores y medir qué tan parecidos son."""
from __future__ import annotations

import math
from typing import Protocol


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class AzureEmbedder:
    """Llama al deployment de embeddings (ya viene resuelto). Manda los textos en lotes."""

    def __init__(self, client, deployment: str, batch_size: int = 64):
        self.client, self.deployment, self.batch_size = client, deployment, batch_size
        self.tokens = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            r = self.client.embeddings.create(model=self.deployment, input=texts[i:i + self.batch_size])
            self.tokens += getattr(r.usage, "total_tokens", 0) or 0
            vectors.extend(item.embedding for item in sorted(r.data, key=lambda d: d.index))
        return vectors


# ---------- BASE 2 ----------
def cosine(a: list[float], b: list[float]) -> float:
    """Similitud coseno: producto punto dividido por el producto de las normas.

    1.0 = misma dirección · 0.0 = sin relación. Si algún vector es todo ceros, devuelve 0.0.
    """
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)
