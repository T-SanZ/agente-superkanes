"""Conceptos de embeddings — SOLUCIÓN DE REFERENCIA (rama s3-end).

Una función por concepto del deck «Embeddings en la práctica». Valida cada una con:
    pytest tests/conceptos -k c1      # capítulo 1 · qué son
    pytest tests/conceptos -k c2      # capítulo 2 · aplicaciones
    pytest tests/conceptos -k c3      # capítulo 3 · bases vectoriales
Y míralos con tu Azure real: python -m conceptos.demo
"""
from __future__ import annotations

import operator
from collections.abc import Callable

from rag.embeddings import cosine

# ---------------- CAPÍTULO 1 · qué son ----------------

def embed_batch(client, deployment: str, texts: list[str]) -> list[list[float]]:
    """C1.2 · Un solo request para N textos. Devuelve un vector por texto, EN EL MISMO ORDEN.

    La API devuelve `r.data` con un `.index` por texto: ordena por él antes de sacar `.embedding`.
    """
    r = client.embeddings.create(model=deployment, input=texts)
    return [d.embedding for d in sorted(r.data, key=lambda d: d.index)]


def cosine_distance(a: list[float], b: list[float]) -> float:
    """C1.3 · Distancia coseno = 1 − similitud coseno. Va de 0 (iguales) a 2 (opuestos)."""
    return 1.0 - cosine(a, b)


# ---------------- CAPÍTULO 2 · aplicaciones ----------------

def top_n(query: list[float], vectors: list[list[float]], n: int = 3) -> list[tuple[int, float]]:
    """C2.1 · Búsqueda semántica: [(índice, similitud)] de los n más parecidos, de mayor a menor."""
    scored = [(i, cosine(query, v)) for i, v in enumerate(vectors)]
    return sorted(scored, key=lambda p: p[1], reverse=True)[:n]


def doc_text(doc: dict) -> str:
    """C2.1 · Embedding enriquecido: título, tema y palabras clave en un solo texto.

    Formato exacto (3 líneas):
        Título: <titulo>
        Tema: <tema>
        Palabras clave: <clave1>, <clave2>
    """
    return (f"Título: {doc['titulo']}\n"
            f"Tema: {doc['tema']}\n"
            f"Palabras clave: {', '.join(doc['claves'])}")


def mean_vector(vectors: list[list[float]]) -> list[float]:
    """C2.2 · El «perfil» del usuario: promedio posición por posición (como np.mean(axis=0))."""
    if not vectors:
        raise ValueError("se necesita al menos un vector")
    return [sum(col) / len(vectors) for col in zip(*vectors)]


def recommend(history: list[list[float]], catalog: list[list[float]], seen: set[int],
              n: int = 3) -> list[int]:
    """C2.2 · Recomienda los n del catálogo más parecidos al promedio del historial,
    SIN repetir los índices que ya vio (`seen`). Devuelve índices del catálogo."""
    profile = mean_vector(history)
    ranked = top_n(profile, catalog, n=len(catalog))
    return [i for i, _ in ranked if i not in seen][:n]


def classify(text_vec: list[float], class_vecs: list[list[float]], labels: list[str]) -> str:
    """C2.3 · Zero-shot: la etiqueta cuya descripción es más parecida al texto."""
    best = max(range(len(class_vecs)), key=lambda i: cosine(text_vec, class_vecs[i]))
    return labels[best]


# ---------------- CAPÍTULO 3 · bases vectoriales ----------------

def memory_mb(n_vectors: int, dims: int = 1536, bytes_per_number: int = 8) -> float:
    """C3.1 · Megabytes (10^6 bytes) que ocupan n vectores en memoria."""
    return n_vectors * dims * bytes_per_number / 1_000_000


_OPS: dict[str, Callable] = {"$eq": operator.eq, "$ne": operator.ne, "$gt": operator.gt,
                             "$gte": operator.ge, "$lt": operator.lt, "$lte": operator.le}


def matches(meta: dict, where: dict) -> bool:
    """C3.3 · Filtro de metadatos al estilo de las bases vectoriales.

    where = {"tema": "Servicios"}                          → igual a
    where = {"anio": {"$gt": 2024}}                        → $eq $ne $gt $gte $lt $lte
    where = {"$and": [w1, w2]}  ·  {"$or": [w1, w2]}       → combinar
    Un campo que no existe en `meta` no cumple.
    """
    if "$and" in where:
        return all(matches(meta, w) for w in where["$and"])
    if "$or" in where:
        return any(matches(meta, w) for w in where["$or"])
    for field, cond in where.items():
        if field not in meta:
            return False
        if not isinstance(cond, dict):
            cond = {"$eq": cond}
        for op, value in cond.items():
            if not _OPS[op](meta[field], value):
                return False
    return True


def embedding_cost(tokens: int, price_per_million: float = 0.02) -> float:
    """C3.3 · Costo en US$ de embeber `tokens` (text-embedding-3-small: US$0,02 por millón)."""
    return tokens / 1_000_000 * price_per_million
