"""El RAG del Lab 2 convertido en herramienta: el modelo decide CUÁNDO buscar en tus documentos.

Viene resuelto. Es la pieza que en la Sesión 5 se vuelve el nodo `retrieve` del grafo.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from tools.base import Tool


class BuscarArgs(BaseModel):
    consulta: str = Field(min_length=2, max_length=300, description="Qué buscar en los documentos, en palabras clave")
    k: int = Field(default=4, ge=1, le=8, description="Cuántos fragmentos traer")


def make_buscar_documentos(store, embedder) -> Tool:
    def buscar(consulta: str, k: int = 4) -> list[dict]:
        [vec] = embedder.embed([consulta])
        return [{"n": i, "fuente": h.chunk.citation, "texto": h.chunk.text, "similitud": round(h.score, 3)}
                for i, h in enumerate(store.search(vec, k=k), start=1)]

    return Tool(
        name="buscar_documentos",
        description=("Busca en los documentos del equipo (reglamentos, guías, FAQ) y devuelve fragmentos numerados. "
                     "Úsala para cualquier pregunta que se responda con esos documentos. Cita [n] al responder."),
        args=BuscarArgs,
        fn=buscar,
    )
