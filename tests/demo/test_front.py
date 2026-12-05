"""S9 · la página del agente se sirve en / y no ensucia /metrics."""
from fastapi.testclient import TestClient

from app.main import app


def test_home_sirve_la_pagina():
    r = TestClient(app).get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "/agent" in r.text and "X-Cost-USD" in r.text


def test_home_no_cuenta_en_metrics():
    c = TestClient(app)
    antes = c.get("/metrics").json()["peticiones"]
    c.get("/")
    assert c.get("/metrics").json()["peticiones"] == antes


def test_home_con_dominio_viajes_sirve_altura(monkeypatch):
    monkeypatch.setenv("DOMINIO", "viajes")
    r = TestClient(app).get("/")
    assert r.status_code == 200 and "Altura" in r.text and "buscar_vuelos" in r.text
