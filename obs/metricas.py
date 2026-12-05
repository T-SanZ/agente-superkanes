"""RETO 1 · /metrics: el tablero del agente sin herramientas externas.

Guarda las últimas N líneas de log en memoria (se pierden al reiniciar: para historia, los logs de Azure).
"""
from __future__ import annotations

from collections import deque

ULTIMAS: deque[dict] = deque(maxlen=1000)


def percentil(valores: list[float], p: float) -> float | None:
    """Percentil por rango más cercano: el valor en la posición ceil(p/100 × n) de la lista ordenada."""
    if not valores:
        return None
    v = sorted(valores)
    import math
    i = max(1, math.ceil(p / 100 * len(v)))
    return v[i - 1]


def resumen_metricas(lineas: list[dict]) -> dict:
    """Agrega las líneas: peticiones, costo total y por petición, latencia p50/p95, tokens, versiones de prompt y por ruta."""
    con_modelo = [l for l in lineas if l.get("llamadas")]
    costos = [l["costo_usd"] for l in con_modelo]
    ms = [l["ms"] for l in lineas]
    por_ruta: dict[str, dict] = {}
    for l in lineas:
        r = por_ruta.setdefault(l["path"], {"peticiones": 0, "costo_usd": 0.0})
        r["peticiones"] += 1
        r["costo_usd"] = round(r["costo_usd"] + l.get("costo_usd", 0.0), 6)
    versiones: dict[str, int] = {}
    for l in lineas:
        for v in l.get("prompt_versions", []):
            versiones[v] = versiones.get(v, 0) + 1
    return {
        "peticiones": len(lineas),
        "errores": sum(1 for l in lineas if l.get("status", 200) >= 500),
        "costo_total_usd": round(sum(costos), 6),
        "costo_p50_usd": percentil(costos, 50),
        "ms_p50": percentil(ms, 50),
        "ms_p95": percentil(ms, 95),
        "tokens_in": sum(l.get("tokens_in", 0) for l in lineas),
        "tokens_out": sum(l.get("tokens_out", 0) for l in lineas),
        "por_ruta": por_ruta,
        "prompt_versions": versiones,
    }
