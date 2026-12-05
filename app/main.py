"""API del agente (Lab 3 + EXTRA del Lab 4) — SOLUCIÓN DE REFERENCIA (rama s5-end).

    uvicorn app.main:app --reload        → http://127.0.0.1:8000/docs

Niveles:
  BASE   POST /chat: validación (422), respuesta del RAG (200) e índice faltante (503).
  RETO   fuentes en el JSON (vacías si se abstiene) + GET /healthz?deep=true que prueba el modelo.
  EXTRA  middleware: X-Request-ID y una línea JSON de log por request (lo que lees en Container Apps).
  Lab 4 EXTRA  POST /agent: el loop de herramientas detrás de HTTP (festivos, calendario y tus documentos).
  Lab 5 RETO   POST /agent con thread_id: el grafo de LangGraph con memoria por conversación.
"""
from __future__ import annotations

import json
import os
import logging
import time
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from agent.agent import Agent
from agent.config import Settings
from agent.llm import make_client
from rag.stores import open_store, store_kind
from obs.metricas import ULTIMAS, resumen_metricas
from obs.prompts import log_prompts, redactar
from obs.traza import abrir, actual, linea_log
from obs.langsmith import cerrar, raiz
from app.deps import Rag, get_client, get_graph, get_rag, get_registry, get_settings

app = FastAPI(title="Lumen Innovations · Agente del equipo")
log = logging.getLogger("lumen.access")
STATIC = Path(__file__).parent / "static"


# ---------- S9 · la cara del agente: una página que muestra fuentes, herramientas y costo de cada respuesta ----------
@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    # S9 demo: con DOMINIO=viajes la cara es Altura (aerolínea de demostración); sin ella, la consola del curso
    viajes = os.getenv("DOMINIO", "").strip().lower() == "viajes"
    return FileResponse(STATIC / ("altura.html" if viajes else "index.html"))
logging.basicConfig(level=logging.INFO, format="%(message)s")


# ---------- BASE 1 · el contrato de entrada y salida ----------
class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000, description="La pregunta del usuario")
    k: int = Field(default=4, ge=1, le=10, description="Cuántos chunks recuperar")


class Source(BaseModel):          # RETO 1
    n: int
    source: str
    page: int | None = None
    score: float
    fragmento: str = ""           # S9: el texto citado, para mostrarlo en la interfaz


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source] = []    # RETO 1
    traza: dict | None = None     # S9: cada llamada al modelo con tokens, ms y costo (lo mismo que la línea JSON)


def _traza_publica() -> dict | None:
    """S9: lo que obs/traza.py ya midió en esta petición, en forma para la interfaz."""
    tr = actual()
    if tr is None:
        return None
    llamadas = [{"tipo": l.kind, "modelo": l.modelo, "tokens_in": l.prompt_tokens, "tokens_out": l.completion_tokens,
                 "ms": l.ms, "costo_usd": l.costo_usd} for l in tr.llamadas]
    return {"rid": tr.rid, "llamadas": llamadas, "costo_usd": round(sum(l["costo_usd"] for l in llamadas), 6),
            "ms_modelo": round(sum(l["ms"] for l in llamadas), 1)}


# ---------- BASE 2 · el endpoint ----------
@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, rag: Rag = Depends(get_rag)) -> ChatResponse:
    if log_prompts() and actual() is not None:      # S8 RETO 2: solo con LOG_PROMPTS=1, recortado y tapado
        actual().extra["pregunta"] = redactar(req.question)
    tr = actual()
    with raiz("POST /chat", {"question": req.question, "k": req.k}, tr.rid if tr else None) as run:   # S8 EXTRA
        result = rag.ask(req.question, k=req.k)
        # RETO 1: si se abstuvo, no hay fuentes que mostrar (B-09).
        sources = [] if result.abstained else [
            Source(n=i, source=h.chunk.source, page=h.chunk.page, score=round(h.score, 3),
                   fragmento=h.chunk.text[:400])
            for i, h in enumerate(result.hits, start=1)
        ]
        resp = ChatResponse(answer=result.text, sources=sources, traza=_traza_publica())
        cerrar(run, resp.model_dump(), tr)
    return resp


# ---------- BASE 3 · sin índice no es culpa del usuario: 503, no 500 ----------
@app.exception_handler(FileNotFoundError)
def index_missing(request: Request, exc: FileNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": f"{exc}. Corre: python -m rag.ingest"})


# ---------- Lab 4 EXTRA + Lab 5 RETO 2 · el agente con herramientas y MEMORIA por HTTP ----------
class AgentRequest(ChatRequest):
    thread_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9_-]+$",
                                  description="Mismo thread_id = misma conversación. Vacío: se crea uno nuevo.")


class AgentResponse(BaseModel):
    answer: str
    thread_id: str = ""
    tools_used: list[str] = []
    steps: int = 0
    pasos: list[dict] = []        # S9: cada herramienta con sus argumentos y su resultado
    traza: dict | None = None     # S9: llamadas al modelo de esta petición


@app.post("/agent", response_model=AgentResponse)
def agent_endpoint(req: AgentRequest, graph=Depends(get_graph)) -> AgentResponse:
    thread_id = req.thread_id or uuid.uuid4().hex[:12]
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 10}
    tr = actual()
    # S8 EXTRA: thread_id en la metadata → LangSmith agrupa la conversación en la vista «Threads»
    with raiz("POST /agent", {"question": req.question}, tr.rid if tr else None, thread_id=thread_id) as run:
        antes = len(graph.get_state(config).values.get("messages", []))
        state = graph.invoke({"messages": [{"role": "user", "content": req.question}]}, config)
        nuevos = state["messages"][antes:]
        usadas = [c["function"]["name"] for m in nuevos for c in m.get("tool_calls", [])]
        vueltas = sum(1 for m in nuevos if m["role"] == "assistant")
        resultados = {m.get("tool_call_id"): m.get("content", "") for m in nuevos if m["role"] == "tool"}
        pasos = [{"herramienta": c["function"]["name"], "argumentos": c["function"]["arguments"],
                  "resultado": (resultados.get(c["id"]) or "")[:6000]}
                 for m in nuevos for c in m.get("tool_calls", [])]
        resp = AgentResponse(answer=state["messages"][-1]["content"], thread_id=thread_id,
                             tools_used=usadas, steps=vueltas, pasos=pasos, traza=_traza_publica())
        cerrar(run, resp.model_dump(), tr)
    return resp


# ---------- RETO 2 · /healthz que prueba el modelo ----------
@app.get("/healthz")
def healthz(deep: bool = False, settings: Settings = Depends(get_settings)):
    body = {"status": "ok", "team": settings.team_name}
    # Lab 7 EXTRA · /healthz dice qué base vectorial está usando (y con deep=true, cuántos chunks tiene)
    body["store"] = store_kind()
    if not deep:
        return body
    try:  # informativo: sin índice /chat ya responde 503; aquí solo se reporta
        body["chunks"] = open_store().count()
    except Exception as exc:
        body["chunks"] = f"error: {type(exc).__name__}"
    try:
        Agent(client=make_client(settings), deployment=settings.chat_deployment, system_prompt="Responde solo: ok",
              temperature=None, reasoning_effort=settings.reasoning_effort).ask("ping")
        body["model"] = "ok"
        return body
    except Exception as exc:  # 401, 404, 429, red…: el tipo basta para diagnosticar
        body.update(status="degraded", model=f"error: {type(exc).__name__}")
        return JSONResponse(status_code=503, content=body)


# ---------- S3 EXTRA → S8 · una traza por petición: request id, costo, tokens y prompt ----------
@app.middleware("http")
async def access_log(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    traza = abrir(rid, request.url.path)
    response = await call_next(request)
    linea = linea_log(traza, response.status_code, {"method": request.method})
    response.headers["X-Request-ID"] = rid
    response.headers["X-Cost-USD"] = f"{linea.get('costo_usd', 0.0):.6f}"
    response.headers["X-Tokens"] = f"{linea.get('tokens_in', 0)}+{linea.get('tokens_out', 0)}"
    if request.url.path not in ("/metrics", "/healthz", "/", "/favicon.ico"):   # S9: la página no cuenta
        ULTIMAS.append(linea)
    log.info(json.dumps(linea, ensure_ascii=False))
    return response


# ---------- Lab 8 RETO 1 · el tablero del agente ----------
@app.get("/metrics")
def metrics():
    """Costo, latencia y tokens de las últimas peticiones (en memoria; la historia está en los logs de Azure)."""
    return resumen_metricas(list(ULTIMAS))
