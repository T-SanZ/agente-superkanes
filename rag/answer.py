"""Generación: armar el prompt con los chunks recuperados y responder citando."""
from __future__ import annotations

from dataclasses import dataclass

from agent.agent import Agent
from agent.defensas import REGLA_DATOS, con_canario, envolver, filtrar_salida
from rag.embeddings import Embedder
from rag.store import Hit, VectorStore
from obs.langsmith import recuperador

RAG_SYSTEM = """Respondes SOLO con la información de las FUENTES que te da el usuario.
Reglas:
1. Cada afirmación lleva su cita entre corchetes con el número de la fuente, por ejemplo [1] o [2].
2. Si las fuentes no tienen la respuesta, di exactamente: «No lo encuentro en los documentos.» La abstención va SIN citas: no agregues [1], [2] ni ningún número.
3. No inventes datos, nombres ni cifras que no estén en las fuentes.
4. Responde en español, en máximo 5 líneas.
5. """ + REGLA_DATOS

NOT_FOUND = "No lo encuentro en los documentos."


@dataclass
class Answer:
    text: str
    hits: list[Hit]

    @property
    def abstained(self) -> bool:
        """True si el modelo dijo que no está en los documentos (entonces no se citan fuentes)."""
        return self.text.strip().startswith(NOT_FOUND)


def clean_abstention(text: str) -> str:
    """B-09: si el modelo se abstuvo pero igual pegó citas ([1][2]…), devuelve la abstención limpia.

    La regla 2 de RAG_SYSTEM ya lo pide; esto es la red de seguridad determinista,
    porque un prompt reduce la falla pero no la garantiza.
    """
    return NOT_FOUND if NOT_FOUND.rstrip(".") in text else text


# ---------- BASE 4 ----------
def build_user_message(question: str, hits: list[Hit]) -> str:
    """Arma el mensaje del usuario con las fuentes numeradas y la pregunta al final.

    Formato de cada fuente (numeradas desde 1):
        [1] (archivo.pdf, p. 3)
        texto del chunk
    Separa las fuentes con una línea en blanco y termina con:
        PREGUNTA: <la pregunta>
    """
    blocks = [f"[{i}] ({h.chunk.citation})\n{envolver(h.chunk.text)}" for i, h in enumerate(hits, start=1)]  # S6: delimitado
    return "FUENTES:\n\n" + "\n\n".join(blocks) + f"\n\nPREGUNTA: {question}"


@recuperador
def recuperar(question: str, store: VectorStore, embedder: Embedder, k: int = 4) -> list[Hit]:
    """Embebe la pregunta y busca los k chunks más parecidos (S8 EXTRA: en LangSmith se ve como «retriever»)."""
    [qvec] = embedder.embed([question])
    return store.search(qvec, k=k)


def answer(question: str, store: VectorStore, embedder: Embedder, client, deployment: str,
           k: int = 4, reasoning_effort: str | None = None) -> Answer:
    """Recupera, arma el prompt y llama al modelo (ya viene resuelto: usa tu Agent del Lab 1)."""
    hits = recuperar(question, store, embedder, k)
    if not hits:
        return Answer(NOT_FOUND, [])
    agent = Agent(client=client, deployment=deployment, system_prompt=con_canario(RAG_SYSTEM),  # S6: canario
                  temperature=None, reasoning_effort=reasoning_effort)
    texto = filtrar_salida(agent.ask(build_user_message(question, hits)))        # S6: si se filtra, se bloquea
    return Answer(clean_abstention(texto), hits)
