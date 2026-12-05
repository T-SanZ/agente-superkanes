"""Simulador de la API de festivos (Nager.Date) para probar sin red.

  año 2026 → 3 festivos de ejemplo (uno en diciembre)
  año 2030 → 404 (sin datos)
  año 2031 → 500 (API caída)
  año 2032 → tarda 8 s (más que el timeout de la herramienta)
"""
from __future__ import annotations

import socket
import threading
import time

import uvicorn
from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI()
CALLS: list[int] = []

FESTIVOS_2026 = [
    {"date": "2026-11-16", "localName": "Independencia de Cartagena", "name": "Independence of Cartagena"},
    {"date": "2026-12-08", "localName": "Inmaculada Concepción", "name": "Immaculate Conception"},
    {"date": "2026-12-25", "localName": "Navidad", "name": "Christmas Day"},
]


@app.get("/api/v3/PublicHolidays/{year}/{country}")
def holidays(year: int, country: str):
    CALLS.append(year)
    if year == 2030:
        return JSONResponse(status_code=404, content={})
    if year == 2031:
        return JSONResponse(status_code=500, content={"error": "boom"})
    if year == 2032:
        time.sleep(8)
    return FESTIVOS_2026


def start() -> str:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    return f"http://127.0.0.1:{port}"
