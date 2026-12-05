"""Pruebas de la plantilla: corren en verde en TODAS las ramas de checkpoint."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent.config import normalize_endpoint
from tests import fake_azure

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("raw,expected", [
    ("https://r.openai.azure.com", "https://r.openai.azure.com/openai/v1/"),
    ("https://r.openai.azure.com/", "https://r.openai.azure.com/openai/v1/"),
    ("https://r.openai.azure.com/openai", "https://r.openai.azure.com/openai/v1/"),
    ("https://r.openai.azure.com/openai/v1/", "https://r.openai.azure.com/openai/v1/"),
    ("https://proxy.example.io/v1", "https://proxy.example.io/v1/"),
    ("", ""),
])
def test_normalize_endpoint(raw, expected):
    assert normalize_endpoint(raw) == expected


def test_healthz():
    from app.main import app
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200 and r.json()["status"] == "ok"


@pytest.fixture(scope="module")
def azure_url():
    return fake_azure.start()


def run_check(tmp_path, env: dict) -> subprocess.CompletedProcess:
    (tmp_path / ".env").write_text("\n".join(f"{k}={v}" for k, v in env.items()))
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("AZURE_", "CHAT_", "EMBEDDINGS_"))}
    clean["PYTHONPATH"] = str(ROOT)
    return subprocess.run([sys.executable, str(ROOT / "check_setup.py")], cwd=tmp_path,
                          capture_output=True, text=True, env=clean, timeout=60)


def base_env(url, **over):
    env = {"AZURE_OPENAI_ENDPOINT": url, "AZURE_OPENAI_API_KEY": "good",
           "CHAT_DEPLOYMENT": "chat", "EMBEDDINGS_DEPLOYMENT": "embeddings"}
    env.update(over)
    return env


def test_check_setup_green(tmp_path, azure_url):
    r = run_check(tmp_path, base_env(azure_url))
    assert r.returncode == 0, r.stdout
    assert "TODO EN VERDE" in r.stdout


def test_check_setup_no_env(tmp_path):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("AZURE_", "CHAT_", "EMBEDDINGS_"))}
    clean["PYTHONPATH"] = str(ROOT)
    r = subprocess.run([sys.executable, str(ROOT / "check_setup.py")], cwd=tmp_path,
                       capture_output=True, text=True, env=clean, timeout=60)
    assert r.returncode == 1 and "cp .env.example .env" in r.stdout


@pytest.mark.parametrize("over,needle", [
    ({"AZURE_OPENAI_API_KEY": "bad"}, "401 llave inválida"),
    ({"CHAT_DEPLOYMENT": "missing"}, "404 no existe el deployment 'missing'"),
    ({"EMBEDDINGS_DEPLOYMENT": "missing"}, "Modelo de embeddings: 404"),
    ({"CHAT_DEPLOYMENT": "throttled"}, "429 sin cuota"),
    ({"AZURE_OPENAI_API_KEY": "pega-aqui-tu-llave"}, "Variables sin llenar"),
])
def test_check_setup_errors_have_fix(tmp_path, azure_url, over, needle):
    r = run_check(tmp_path, base_env(azure_url, **over))
    assert r.returncode == 1
    assert needle in r.stdout and "Solución:" in r.stdout


def test_check_setup_no_temperature_is_warning_only(tmp_path, azure_url):
    r = run_check(tmp_path, base_env(azure_url, CHAT_DEPLOYMENT="notemp"))
    assert r.returncode == 0, r.stdout
    assert "no acepta temperature" in r.stdout


def test_check_setup_unreachable(tmp_path):
    r = run_check(tmp_path, base_env("http://127.0.0.1:1"))
    assert r.returncode == 1 and "no hay conexión" in r.stdout


def test_check_setup_reasoning_rejected_is_warning_only(tmp_path, azure_url):
    r = run_check(tmp_path, base_env(azure_url, CHAT_DEPLOYMENT="noreason", REASONING_EFFORT="minimal"))
    assert r.returncode == 0, r.stdout
    assert "no acepta REASONING_EFFORT" in r.stdout


def test_rag_corpus_loads_and_index_roundtrip(tmp_path):
    """S2+: la carga de documentos y la persistencia del índice vienen resueltas."""
    from rag.chunker import Chunk
    from rag.loader import load_documents
    from rag.store import InMemoryStore

    docs = load_documents(ROOT / "data" / "corpus-ejemplo")
    assert {d.source for d in docs} >= {"faq-tecnica.md", "glosario.md"}
    s = InMemoryStore()
    s.add([Chunk("a", "x.md", 2, "hola")], [[0.1, 0.2]])
    s.save(tmp_path / "i.json")
    again = InMemoryStore.load(tmp_path / "i.json")
    assert again.count() == 1 and again.chunks[0].citation == "x.md, p. 2"


def test_abstention_goes_without_citations():
    """B-09 (S2): el modelo se abstenía pero igual citaba [1][2][3][4]."""
    from rag.answer import NOT_FOUND, RAG_SYSTEM, Answer, clean_abstention
    assert "SIN citas" in RAG_SYSTEM
    assert clean_abstention(NOT_FOUND + " [1][2][3][4]") == NOT_FOUND
    assert clean_abstention("No lo encuentro en los documentos [1].") == NOT_FOUND
    assert clean_abstention("El horario es de 8 a 5 [1].") == "El horario es de 8 a 5 [1]."
    assert Answer(NOT_FOUND, []).abstained and not Answer("Sí [1].", []).abstained


def test_deploy_files_present():
    sh = (ROOT / "infra" / "deploy.sh").read_text()
    assert "az containerapp up" in sh and "secretref:" in sh
    assert "data/index.json" in (ROOT / "Dockerfile").read_text()


def test_deploy_lleva_la_base_vectorial():
    """S7: la imagen copia data/ (index.json o chroma/) y deploy.sh pasa VECTOR_STORE."""
    import re
    assert re.search(r"COPY\s+(--chown=\S+\s+)?data\s+\./data", (ROOT / "Dockerfile").read_text())
    assert "COPY obs ./obs" in (ROOT / "Dockerfile").read_text()       # S8: la observabilidad viaja en la imagen
    assert "VECTOR_STORE" in (ROOT / "infra" / "deploy.sh").read_text()
