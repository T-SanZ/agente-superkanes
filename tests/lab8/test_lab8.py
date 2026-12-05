"""Pruebas del Lab 8 · Observa tu agente. En s8-start fallan a propósito.

    pytest tests/lab8 -k base      # costo por llamada, traza por petición, línea de log y headers
    pytest tests/lab8 -k reto      # /metrics (costo y latencia agregados) + versión del prompt y privacidad
    pytest tests/lab8 -k extra     # imagen de dos etapas que corre sin root
    pytest tests/lab8 -k rubrica   # README del equipo: arquitectura, cómo correrlo, costo (R8)

Sin Azure y sin gastar: el simulador (tests/fake_azure.py) devuelve tokens como el modelo real.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from agent.config import Settings
from agent.llm import make_client
from tests import fake_azure

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def raw_client():
    url = fake_azure.start()
    return make_client(Settings(endpoint=url + "/openai/v1/", api_key="good", chat_deployment="chat",
                                embeddings_deployment="embeddings", team_name="equipo-test"))


@pytest.fixture(autouse=True)
def precios_fijos(monkeypatch):
    for k in ("PRICE_CHAT_IN", "PRICE_CHAT_OUT", "PRICE_EMB_IN", "LOG_PROMPTS"):
        monkeypatch.delenv(k, raising=False)


# ---------------- BASE ----------------
def test_base_costo_por_llamada():
    from obs.costo import costo
    assert costo(1_000_000, 0, "chat") == 0.25           # 1M de entrada a US$0,25
    assert costo(0, 1_000_000, "chat") == 2.0            # 1M de salida a US$2,00
    assert costo(1200, 300, "chat") == 0.0009            # una pregunta típica del RAG
    assert costo(1_000_000, 0, "embeddings") == 0.02


def test_base_precio_desde_el_entorno(monkeypatch):
    from obs.costo import costo
    monkeypatch.setenv("PRICE_CHAT_IN", "1.0")
    assert costo(1_000_000, 0, "chat") == 1.0             # el precio cambia sin tocar código


def test_base_traza_registra_cada_llamada(raw_client):
    from obs.traza import abrir, instrumentar
    client = instrumentar(raw_client)
    t = abrir("rid1", "/chat")
    client.chat.completions.create(model="chat", messages=[{"role": "system", "content": "Eres útil."},
                                                           {"role": "user", "content": "hola"}])
    client.embeddings.create(model="embeddings", input=["hola"])
    assert [l.kind for l in t.llamadas] == ["chat", "embeddings"]
    chat = t.llamadas[0]
    assert chat.prompt_tokens > 0 and chat.completion_tokens > 0 and chat.ms >= 0
    assert chat.costo_usd > 0


def test_base_linea_de_log():
    from obs.traza import Llamada, Traza, linea_log
    t = Traza("abc", "/chat")
    t.registrar(Llamada("embeddings", "embeddings", 10, 0, 5.0))
    t.registrar(Llamada("chat", "chat", 1200, 300, 900.0, "a1b2c3d4"))
    linea = linea_log(t, 200)
    assert linea["rid"] == "abc" and linea["status"] == 200 and linea["llamadas"] == 2
    assert linea["tokens_in"] == 1210 and linea["tokens_out"] == 300
    assert linea["costo_usd"] == 0.0009                  # 0,0009 del chat + 0,0000002 del embedding, redondeado
    assert linea["prompt_versions"] == ["a1b2c3d4"]


def test_base_chat_devuelve_costo_en_headers(raw_client):
    from fastapi.testclient import TestClient
    from app.deps import Rag, get_rag
    from app.main import app
    from obs.traza import instrumentar
    from rag.chunker import Chunk
    from rag.store import InMemoryStore
    from tests.lab2.test_lab2 import FakeEmbedder
    emb = FakeEmbedder()
    store = InMemoryStore()
    store.add([Chunk("1", "faq.md", None, "El error 429 es cuota agotada.")], emb.embed(["El error 429 es cuota agotada."]))
    app.dependency_overrides[get_rag] = lambda: Rag(store, emb, instrumentar(raw_client), "chat")
    try:
        r = TestClient(app).post("/chat", json={"question": "¿qué es el error 429?"})
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 200
    assert float(r.headers["X-Cost-USD"]) > 0
    assert re.fullmatch(r"\d+\+\d+", r.headers["X-Tokens"])


# ---------------- RETO ----------------
def test_reto_metricas_agregadas():
    from obs.metricas import percentil, resumen_metricas
    assert percentil([5, 1, 3, 2, 4], 50) == 3 and percentil([], 50) is None
    lineas = [{"path": "/chat", "status": 200, "ms": 900, "llamadas": 2, "costo_usd": 0.001, "tokens_in": 1200,
               "tokens_out": 300, "prompt_versions": ["v1"]},
              {"path": "/chat", "status": 200, "ms": 1500, "llamadas": 2, "costo_usd": 0.003, "tokens_in": 2000,
               "tokens_out": 500, "prompt_versions": ["v1"]},
              {"path": "/agent", "status": 503, "ms": 50, "llamadas": 0, "costo_usd": 0.0, "tokens_in": 0,
               "tokens_out": 0, "prompt_versions": []}]
    m = resumen_metricas(lineas)
    assert m["peticiones"] == 3 and m["errores"] == 1
    assert m["costo_total_usd"] == 0.004 and m["costo_p50_usd"] == 0.001
    assert m["ms_p95"] == 1500 and m["tokens_in"] == 3200
    assert m["por_ruta"]["/chat"] == {"peticiones": 2, "costo_usd": 0.004}
    assert m["prompt_versions"] == {"v1": 2}


def test_reto_endpoint_metrics():
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app).get("/metrics")
    assert r.status_code == 200 and {"peticiones", "costo_total_usd", "ms_p95"} <= set(r.json())


def test_reto_version_del_prompt():
    from obs.prompts import prompt_version
    base = "Eres el asistente de la biblioteca. " * 30
    assert prompt_version(base) == prompt_version(base)
    assert len(prompt_version(base)) == 8
    assert prompt_version(base) != prompt_version("Otro prompt")
    assert prompt_version(base + "\n\nResumen de esta conversación: …") == prompt_version(base)   # lo dinámico no cambia la versión
    assert prompt_version(None) is None


def test_reto_logs_sin_datos_personales(monkeypatch):
    from obs.prompts import log_prompts, redactar
    assert log_prompts() is False                          # por defecto NO se guarda el texto
    monkeypatch.setenv("LOG_PROMPTS", "1")
    assert log_prompts() is True
    t = redactar("Soy ana@uni.edu.co, cédula 1061234567, ¿horario?")
    assert "ana@" not in t and "1061234567" not in t and "[correo]" in t and "[número]" in t
    assert len(redactar("x" * 500)) == 201


# ---------------- EXTRA ----------------
def stages() -> list[str]:
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    lines = [l for l in text.splitlines() if not l.strip().startswith("#")]
    out, cur = [], []
    for l in lines:
        if l.strip().upper().startswith("FROM ") and cur:
            out.append("\n".join(cur)); cur = []
        cur.append(l)
    out.append("\n".join(cur))
    return [s for s in out if s.strip().upper().startswith("FROM ")]


def test_extra_imagen_dos_etapas_sin_root():
    s = stages()
    assert len(s) >= 2 and re.search(r"(?i)^FROM\s+\S+\s+AS\s+\w+", s[0]), "FROM ... AS build"
    final = s[-1]
    assert "COPY --from=" in final and "pip install" not in final
    users = re.findall(r"(?im)^USER\s+(\S+)", final)
    assert users and users[-1].lower() not in ("root", "0"), "el contenedor no corre como root"
    assert re.search(r"COPY\s+--chown=\S+\s+data\s", final), "COPY --chown=app:app data ./data"


# ---------------- RÚBRICA (R8) ----------------
def seccion() -> str:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "## Nuestro asistente" in text, "falta la sección «## Nuestro asistente» en el README"
    return text.split("## Nuestro asistente", 1)[1]


def test_rubrica_readme_completo():
    s = seccion()
    for h in ("### Arquitectura", "### Cómo correrlo", "### Costo estimado"):
        assert h in s, f"falta {h}"
    assert "[escribe aquí" not in s, "quedan [escribe aquí] sin llenar"


def test_rubrica_readme_costo_medido():
    costo = seccion().split("### Costo estimado", 1)[1]
    assert re.search(r"US\$\s?\d", costo), "el costo lleva un número en US$"
    assert re.search(r"/metrics|X-Cost-USD|medid", costo, re.I), "y sale de lo que midieron (/metrics o X-Cost-USD)"
