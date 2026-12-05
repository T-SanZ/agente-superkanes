"""BASE 2–3 · Una traza por petición: qué llamadas hizo el agente, cuántos tokens y cuánto tardó cada una.

El middleware de app/main.py abre una traza al llegar la petición y escribe UNA línea JSON al terminar.
`instrumentar(client)` envuelve el cliente del modelo: cada llamada queda en la traza activa, sin tocar el agente.
"""
from __future__ import annotations

import time
from contextvars import ContextVar
from dataclasses import dataclass, field

from obs.costo import costo
from obs.prompts import prompt_version


@dataclass
class Llamada:
    kind: str                 # "chat" | "embeddings"
    modelo: str
    prompt_tokens: int
    completion_tokens: int
    ms: float
    prompt_version: str | None = None

    @property
    def costo_usd(self) -> float:
        return costo(self.prompt_tokens, self.completion_tokens, self.kind)


@dataclass
class Traza:
    rid: str
    path: str
    llamadas: list[Llamada] = field(default_factory=list)
    extra: dict = field(default_factory=dict)       # p. ej. la pregunta recortada si LOG_PROMPTS=1
    t0: float = field(default_factory=time.perf_counter)

    def registrar(self, llamada: Llamada) -> None:
        self.llamadas.append(llamada)


_actual: ContextVar[Traza | None] = ContextVar("traza", default=None)


def abrir(rid: str, path: str) -> Traza:
    t = Traza(rid, path)
    _actual.set(t)
    return t


def actual() -> Traza | None:
    return _actual.get()


def _system(messages) -> str | None:
    for m in messages or []:
        if isinstance(m, dict) and m.get("role") == "system":
            return m.get("content")
    return None


def instrumentar(client):
    """Envuelve chat.completions.create y embeddings.create: mide ms y lee response.usage.
    Si no hay traza activa (CLI, pruebas), la llamada pasa igual y no se registra nada."""
    if getattr(client, "_lumen_instrumentado", False):   # idempotente: envolver dos veces contaría doble
        return client
    chat_create = client.chat.completions.create
    emb_create = client.embeddings.create

    def chat(*args, **kw):
        t0 = time.perf_counter()
        r = chat_create(*args, **kw)
        tr = actual()
        if tr is not None:
            u = getattr(r, "usage", None)
            tr.registrar(Llamada("chat", kw.get("model", "?"), getattr(u, "prompt_tokens", 0) or 0,
                                 getattr(u, "completion_tokens", 0) or 0,
                                 round((time.perf_counter() - t0) * 1000, 1), prompt_version(_system(kw.get("messages")))))
        return r

    def emb(*args, **kw):
        t0 = time.perf_counter()
        r = emb_create(*args, **kw)
        tr = actual()
        if tr is not None:
            u = getattr(r, "usage", None)
            tr.registrar(Llamada("embeddings", kw.get("model", "?"), getattr(u, "prompt_tokens", 0) or 0, 0,
                                 round((time.perf_counter() - t0) * 1000, 1)))
        return r

    client.chat.completions.create = chat
    client.embeddings.create = emb
    client._lumen_instrumentado = True
    return client


def linea_log(traza: Traza, status: int, extra: dict | None = None) -> dict:
    """La línea que se escribe por petición: lo que necesitas para saber cuánto costó y qué pasó."""
    llamadas = traza.llamadas
    out = {
        "rid": traza.rid, "path": traza.path, "status": status,
        "ms": round((time.perf_counter() - traza.t0) * 1000, 1),
        "llamadas": len(llamadas),
        "tokens_in": sum(l.prompt_tokens for l in llamadas),
        "tokens_out": sum(l.completion_tokens for l in llamadas),
        "costo_usd": round(sum(l.costo_usd for l in llamadas), 6),
        "ms_modelo": round(sum(l.ms for l in llamadas), 1),
        "prompt_versions": sorted({l.prompt_version for l in llamadas if l.prompt_version}),
    }
    out.update(traza.extra)
    out.update(extra or {})
    return out
