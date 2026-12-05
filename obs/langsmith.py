"""EXTRA S8 · Las mismas trazas, vistas en una herramienta profesional (LangSmith).

Lo que ya mides a mano (obs/traza.py → línea JSON y /metrics) es lo mismo que muestra una plataforma
de observabilidad: una traza por petición, con cada paso (búsqueda, llamada al modelo, herramienta),
sus tokens, su latencia y su costo. Aquí solo lo enviamos a LangSmith para verlo como árbol.

Apagado por defecto. Para encenderlo, en tu .env:
    LANGSMITH_TRACING=true
    LANGSMITH_API_KEY=lsv2_...
    LANGSMITH_PROJECT=lumen-s8
    # LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com   ← solo si tu cuenta está en la región UE

Sin esas variables todo funciona igual: no se envía nada y las pruebas no necesitan llave.
El grafo de /agent (LangGraph) se traza solo con LANGSMITH_TRACING=true; lo que agregamos aquí es:
  · envolver(client)  → cada llamada al modelo muestra prompt, respuesta y tokens
  · recuperador       → la búsqueda del RAG aparece como paso «retriever» con sus chunks
  · raiz(...)         → una traza raíz por petición con el mismo rid del X-Request-ID y el costo medido
"""
from __future__ import annotations

import os
from contextlib import contextmanager

from langsmith import traceable


def activo() -> bool:
    return os.getenv("LANGSMITH_TRACING", "").strip().lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))


def envolver(client):
    """wrap_openai: cada chat.completions.create / embeddings.create queda como un paso con tokens."""
    if not activo():
        return client
    from langsmith.wrappers import wrap_openai
    return wrap_openai(client)


def _hits_como_documentos(hits) -> dict:
    # LangSmith dibuja los runs «retriever» como documentos si la salida tiene esta forma.
    return {"documents": [{"type": "Document", "page_content": h.chunk.text,
                           "metadata": {"source": h.chunk.citation, "score": round(h.score, 3)}} for h in hits]}


# traceable no hace nada si LANGSMITH_TRACING no está encendido.
recuperador = traceable(name="buscar_en_chroma", run_type="retriever", process_outputs=_hits_como_documentos)


@contextmanager
def raiz(nombre: str, inputs: dict, rid: str | None, **metadata):
    """Traza raíz de una petición. Devuelve el run (o None si está apagado) para agregar salidas y costo."""
    if not activo():
        yield None
        return
    import langsmith as ls
    meta = {"rid": rid, "team": os.getenv("TEAM_NAME"), "vector_store": os.getenv("VECTOR_STORE", "json"), **metadata}
    with ls.trace(nombre, run_type="chain", inputs=inputs, metadata=meta, tags=["lumen", "s8"]) as run:
        yield run


def cerrar(run, outputs: dict, traza) -> None:
    """Pone la respuesta y el costo que ya mide obs/traza.py en la traza raíz (el mismo número del X-Cost-USD)."""
    if run is None:
        return
    if traza is not None:
        from obs.traza import linea_log
        linea = linea_log(traza, 200)
        run.add_metadata({k: linea[k] for k in ("costo_usd", "tokens_in", "tokens_out", "llamadas", "prompt_versions")})
    run.end(outputs=outputs)
