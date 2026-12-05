"""Demo del instructor: AISearchStore habla REST con Azure AI Search. Aquí se prueba contra un
falso en memoria (httpx.MockTransport) que imita la API; la prueba real la corre CC con el servicio Free."""
from __future__ import annotations

import json
import math

import httpx

from rag.aisearch_store import AISearchStore
from rag.chunker import Chunk


def fake_search():
    state = {"index": None, "docs": {}}

    def handler(req: httpx.Request) -> httpx.Response:
        path, body = req.url.path, json.loads(req.content or b"{}")
        if req.method == "PUT":
            state["index"] = body
            return httpx.Response(201, json=body)
        if req.method == "DELETE":
            existed = state["index"] is not None
            state.update(index=None, docs={})
            return httpx.Response(204 if existed else 404)
        if path.endswith("/docs/index"):
            for d in body["value"]:
                state["docs"][d["id"]] = d
            return httpx.Response(200, json={"value": []})
        if path.endswith("/docs/$count"):
            return httpx.Response(404) if state["index"] is None else httpx.Response(200, text=str(len(state["docs"])))
        if path.endswith("/docs/search"):
            q = body["vectorQueries"][0]["vector"]
            docs = list(state["docs"].values())
            if "filter" in body:
                want = body["filter"].split("'")[1]
                docs = [d for d in docs if d["source"] == want]

            def cos(a, b):
                na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
                return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0
            scored = sorted(docs, key=lambda d: cos(q, d["vector"]), reverse=True)[: body["top"]]
            return httpx.Response(200, json={"value": [
                {"@search.score": 1 / (1 + (1 - cos(q, d["vector"]))), **{k: d[k] for k in ("chunk_id", "source", "page", "text")}}
                for d in scored]})
        return httpx.Response(400)

    return state, httpx.Client(base_url="https://x.search.windows.net", transport=httpx.MockTransport(handler))


def test_demo_aisearch_mismo_puerto():
    state, http = fake_search()
    s = AISearchStore("https://x.search.windows.net", "k", "lumen", http=http)
    s.reset()
    assert s.count() == 0
    s.add([Chunk("faq.md#1", "faq.md", None, "error 429"), Chunk("r.pdf#3", "r.pdf", 3, "horario")],
          [[1.0, 0.0], [0.0, 1.0]])
    vec = state["index"]["fields"][-1]
    assert vec["dimensions"] == 2 and state["index"]["vectorSearch"]["algorithms"][0]["hnswParameters"]["metric"] == "cosine"
    assert s.count() == 2
    hits = s.search([0.9, 0.1], k=2)
    assert hits[0].chunk.id == "faq.md#1" and hits[0].chunk.page is None
    assert abs(hits[0].score - 0.9 / math.sqrt(0.82)) < 1e-6      # vuelve al coseno de siempre
    assert [h.chunk.source for h in s.search([0.9, 0.1], k=2, source="r.pdf")] == ["r.pdf"]
    assert hits[1].chunk.citation == "r.pdf, p. 3"
