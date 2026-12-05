"""Pruebas de los conceptos de embeddings. Rojas en s3-start; tu trabajo es ponerlas en verde.

    pytest tests/conceptos -k c1     # qué son: lotes y distancia
    pytest tests/conceptos -k c2     # aplicaciones: búsqueda, enriquecido, recomendación, clasificación
    pytest tests/conceptos -k c3     # bases vectoriales: memoria, filtros, costo

No necesitan Azure: usan un cliente falso y el embedder de bolsa de palabras del Lab 2.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from conceptos.datos import CLASES, DOCS
from conceptos.embeddings import (
    classify,
    cosine_distance,
    doc_text,
    embed_batch,
    embedding_cost,
    matches,
    mean_vector,
    memory_mb,
    recommend,
    top_n,
)
from tests.lab2.test_lab2 import FakeEmbedder

emb = FakeEmbedder().embed


class ShuffledClient:
    """Devuelve los embeddings DESORDENADOS (pasa en la vida real con lotes): hay que ordenar por index."""

    def __init__(self):
        def create(model, input):
            data = [SimpleNamespace(index=i, embedding=[float(i), 1.0]) for i in range(len(input))]
            return SimpleNamespace(data=list(reversed(data)))
        self.embeddings = SimpleNamespace(create=create)


# ---------------- C1 · qué son ----------------
def test_c1_batch_keeps_order():
    vecs = embed_batch(ShuffledClient(), "embeddings", ["a", "b", "c"])
    assert vecs == [[0.0, 1.0], [1.0, 1.0], [2.0, 1.0]]


def test_c1_distance_is_one_minus_similarity():
    assert cosine_distance([0, 1], [1, 0]) == pytest.approx(1.0)
    assert cosine_distance([1, 0], [1, 0]) == pytest.approx(0.0)
    assert cosine_distance([1, 0], [-1, 0]) == pytest.approx(2.0)
    assert cosine_distance([3, 4], [4, 3]) == pytest.approx(1 / 25)


# ---------------- C2 · aplicaciones ----------------
def test_c2_top_n_semantic_search():
    vecs = [[1, 0], [0.7, 0.7], [0, 1], [-1, 0]]
    got = top_n([1, 0.1], vecs, n=2)
    assert [i for i, _ in got] == [0, 1]
    assert got[0][1] >= got[1][1]
    assert len(top_n([1, 0], vecs, n=10)) == 4


def test_c2_doc_text_enriched():
    assert doc_text(DOCS[1]) == ("Título: La biblioteca amplía su horario en temporada de parciales\n"
                                 "Tema: Servicios\n"
                                 "Palabras clave: biblioteca, horario, préstamo")


def test_c2_enriched_text_finds_by_keyword():
    """La consulta usa una palabra que está en las claves pero NO en el título."""
    vecs = emb([doc_text(d) for d in DOCS])
    [q] = emb(["préstamo"])
    assert top_n(q, vecs, n=1)[0][0] == 1
    plain = emb([d["titulo"] for d in DOCS])
    assert top_n(q, plain, n=1)[0][1] == 0.0       # solo con el título, «préstamo» no aparece


def test_c2_mean_vector():
    assert mean_vector([[1, 2], [3, 4]]) == [2, 3]
    with pytest.raises(ValueError):
        mean_vector([])


def test_c2_recommend_excludes_seen():
    vecs = [[1, 0], [0.9, 0.1], [0, 1], [0.8, 0.2]]
    got = recommend([vecs[0]], vecs, seen={0}, n=2)
    assert got == [1, 3]
    assert 0 not in recommend([vecs[0], vecs[1]], vecs, seen={0, 1}, n=4)


def test_c2_classify_zero_shot():
    class_vecs = emb([c["descripcion"] for c in CLASES])
    labels = [c["etiqueta"] for c in CLASES]
    [t] = emb(["torneo de equipos y competencias de fútbol"])
    assert classify(t, class_vecs, labels) == "Deportes"


# ---------------- C3 · bases vectoriales ----------------
def test_c3_memory():
    assert memory_mb(1) == pytest.approx(0.012288)
    assert memory_mb(100_000) == pytest.approx(1228.8)
    assert memory_mb(1000, dims=1536, bytes_per_number=4) == pytest.approx(6.144)


@pytest.mark.parametrize("where,expected", [
    ({"tema": "Servicios"}, [1, 4]),
    ({"anio": {"$gt": 2025}}, [0, 1, 3, 5]),
    ({"tema": {"$ne": "Deportes"}}, [0, 1, 3, 4]),
    ({"$and": [{"tema": "Tecnología"}, {"anio": {"$gte": 2026}}]}, [0, 3]),
    ({"$or": [{"tema": "Deportes"}, {"anio": {"$lt": 2026}}]}, [2, 4, 5]),
    ({"autor": "nadie"}, []),
])
def test_c3_metadata_filters(where, expected):
    assert [i for i, d in enumerate(DOCS) if matches(d, where)] == expected


def test_c3_cost():
    assert embedding_cost(1_000_000) == pytest.approx(0.02)
    assert embedding_cost(1556) == pytest.approx(0.00003112)
