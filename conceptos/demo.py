"""Los conceptos con tu Azure real: python -m conceptos.demo

Usa tu .env (el mismo de S2). Cuesta menos de US$0,0001: son ~12 textos cortos.
"""
from __future__ import annotations

from agent.config import Settings
from agent.llm import make_client
from conceptos.datos import CLASES, DOCS
from conceptos.embeddings import (
    classify,
    cosine_distance,
    doc_text,
    embed_batch,
    matches,
    memory_mb,
    recommend,
    top_n,
)
from rag.embeddings import cosine


def main() -> int:
    s = Settings.from_env()
    client = make_client(s)
    emb = lambda texts: embed_batch(client, s.embeddings_deployment, texts)

    print("== C1 · texto → vector")
    a, b, c = emb(["¿Dónde queda la biblioteca?", "¿Cómo llego a la sala de lectura?", "Resultados del torneo de fútbol"])
    print(f"dimensión: {len(a)}")
    print(f"biblioteca vs sala de lectura → similitud {cosine(a, b):.3f} · distancia {cosine_distance(a, b):.3f}")
    print(f"biblioteca vs torneo de fútbol → similitud {cosine(a, c):.3f} · distancia {cosine_distance(a, c):.3f}")

    print("\n== C2.1 · búsqueda semántica (embeddings enriquecidos)")
    vecs = emb([doc_text(d) for d in DOCS])
    [q] = emb(["quiero aprender machine learning"])
    for i, sim in top_n(q, vecs, n=3):
        print(f"  {sim:.3f}  {DOCS[i]['titulo']}")

    print("\n== C2.2 · recomendación (leyó los docs 0 y 3)")
    for i in recommend([vecs[0], vecs[3]], vecs, seen={0, 3}, n=2):
        print(f"  → {DOCS[i]['titulo']}")

    print("\n== C2.3 · clasificación zero-shot")
    class_vecs = emb([c["descripcion"] for c in CLASES])
    [t] = emb(["El equipo de robótica presenta su dron autónomo"])
    print(f"  «El equipo de robótica presenta su dron autónomo» → {classify(t, class_vecs, [c['etiqueta'] for c in CLASES])}")

    print("\n== C3 · filtros y memoria")
    where = {"$and": [{"tema": "Tecnología"}, {"anio": {"$gte": 2026}}]}
    ok = [i for i, d in enumerate(DOCS) if matches(d, where)]
    for i, sim in top_n(q, [vecs[i] for i in ok], n=3):
        print(f"  {sim:.3f}  {DOCS[ok[i]]['titulo']}")
    print(f"  100.000 chunks en memoria ≈ {memory_mb(100_000):,.0f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
