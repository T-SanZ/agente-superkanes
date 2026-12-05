"""Pruebas del Lab 4 · Tu agente usa herramientas. En s4-start fallan a propósito.

    pytest tests/lab4 -k base     # nivel BASE   (el loop y la herramienta interna)
    pytest tests/lab4 -k reto     # nivel RETO   (la API externa y sus fallas)
    pytest tests/lab4 -k extra    # nivel EXTRA  (tope de vueltas, paralelo, /agent)

No necesitan Azure ni internet: el modelo es el simulador (tests/fake_azure.py) y la API de
festivos también (tests/fake_holidays.py).
"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from agent.config import Settings
from agent.llm import make_client
from agent.tool_loop import STEP_LIMIT, run_tools
from app.deps import get_client, get_registry, get_settings
from app.main import app
from tests import fake_azure, fake_holidays
from tools.base import Registry
from tools.calendario import PROXIMA_SESION, proxima_sesion
from tools.festivos import FESTIVOS, festivos_colombia
from tools.base import ToolError


@pytest.fixture(scope="module")
def azure_url():
    return fake_azure.start()


@pytest.fixture(scope="module")
def holidays_url():
    return fake_holidays.start()


@pytest.fixture(autouse=True)
def use_fake_holidays(monkeypatch, holidays_url):
    monkeypatch.setenv("HOLIDAYS_API_URL", holidays_url)


def client_for(url: str):
    return make_client(Settings(endpoint=url + "/openai/v1/", api_key="good", chat_deployment="chat",
                                embeddings_deployment="embeddings", team_name="equipo-test"))


def registry() -> Registry:
    return Registry().add(PROXIMA_SESION).add(FESTIVOS)


def ask(azure_url, question, deployment="chat", **kw):
    return run_tools(client_for(azure_url), deployment, question, registry(), system="test", **kw)


# ---------------- BASE ----------------
def test_base_schema_lo_que_ve_el_modelo():
    fn = PROXIMA_SESION.schema()["function"]
    assert fn["name"] == "proxima_sesion"
    assert "próxima sesión" in fn["description"]
    fecha = fn["parameters"]["properties"]["fecha"]
    assert "AAAA-MM-DD" in fecha.get("description", "")
    assert fecha.get("pattern") or any(o.get("pattern") for o in fecha.get("anyOf", []))


def test_base_herramienta_interna():
    assert proxima_sesion("2026-11-19") == {"sesion": "S4", "fecha": "2026-11-20", "hora": "18:30",
                                            "tema": "Herramientas (tool calling) y deploy por equipo"}
    assert proxima_sesion("2026-11-21")["sesion"] == "S5"
    assert proxima_sesion("2027-01-01")["sesion"] is None


def test_base_loop_usa_la_herramienta(azure_url):
    run = ask(azure_url, "¿Cuándo es la próxima sesión?")
    assert run.tools_used == ["proxima_sesion"]
    assert run.steps == 2                                   # pide la herramienta → responde
    assert '"sesion": "S4"' in run.calls[0].output
    assert run.text.startswith("final:") and "S4" in run.text   # el resultado volvió al modelo


def test_base_loop_sin_herramienta(azure_url):
    run = ask(azure_url, "Hola, ¿qué es un token?")
    assert run.tools_used == [] and run.steps == 1
    assert run.text == "directo: Hola, ¿qué es un token?"


def test_base_error_vuelve_al_modelo(azure_url):
    run = ask(azure_url, "inventa una herramienta")
    assert "herramienta desconocida" in json.loads(run.calls[0].output)["error"]
    run = ask(azure_url, "fecha malformada")
    errores = [json.loads(c.output).get("error", "") for c in run.calls]
    assert any("argumentos inválidos" in e for e in errores)
    assert run.text.startswith("final:")                    # no se cayó: el modelo leyó el error


# ---------------- RETO ----------------
def test_reto_festivos_valida_antes_de_llamar():
    before = len(fake_holidays.CALLS)
    out = json.loads(registry().execute("festivos_colombia", '{"anio": 1800}'))
    assert "argumentos inválidos" in out["error"] and "anio" in out["error"]
    out = json.loads(registry().execute("festivos_colombia", '{"anio": 2026, "mes": 13}'))
    assert "mes" in out["error"]
    assert len(fake_holidays.CALLS) == before               # no se gastó una llamada a la API


def test_reto_festivos_ok():
    assert festivos_colombia(2026, 12) == [{"fecha": "2026-12-08", "nombre": "Inmaculada Concepción"},
                                           {"fecha": "2026-12-25", "nombre": "Navidad"}]
    assert len(festivos_colombia(2026)) == 3


def test_reto_festivos_api_caida():
    with pytest.raises(ToolError, match="caída"):
        festivos_colombia(2031)
    with pytest.raises(ToolError, match="2030"):
        festivos_colombia(2030)


def test_reto_festivos_timeout():
    with pytest.raises(ToolError, match="no respondió"):
        festivos_colombia(2032)


def test_reto_loop_con_api_externa(azure_url):
    run = ask(azure_url, "¿El 8 de diciembre es festivo?")
    assert run.tools_used == ["festivos_colombia"]
    assert "Inmaculada" in run.text


# ---------------- EXTRA ----------------
def test_extra_tope_de_vueltas(azure_url):
    run = ask(azure_url, "lo que sea", deployment="looper", max_steps=3)
    assert run.steps == 3 and len(run.calls) == 3
    assert run.text == STEP_LIMIT


def test_extra_llamadas_en_paralelo(azure_url):
    run = ask(azure_url, "¿La próxima sesión cae en festivo?")
    assert sorted(run.tools_used) == ["festivos_colombia", "proxima_sesion"]
    assert run.steps == 2                                   # las dos en UNA vuelta


def test_extra_endpoint_agent(azure_url):
    app.dependency_overrides[get_settings] = lambda: Settings(
        endpoint=azure_url + "/openai/v1/", api_key="good", chat_deployment="chat",
        embeddings_deployment="embeddings", team_name="equipo-test")
    app.dependency_overrides[get_client] = lambda: client_for(azure_url)
    app.dependency_overrides[get_registry] = registry
    try:
        api = TestClient(app)
        body = api.post("/agent", json={"question": "¿El 8 de diciembre es festivo?"}).json()
        assert body["tools_used"] == ["festivos_colombia"] and body["steps"] == 2
        assert "Inmaculada" in body["answer"]
        assert api.post("/agent", json={"question": ""}).status_code == 422
    finally:
        app.dependency_overrides.clear()
