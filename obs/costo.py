"""BASE 1 · ¿Cuánto cuesta una llamada? tokens × precio por millón.

Los precios cambian: viven en variables de entorno, no en el código.
Defaults consultados para el bootcamp (verificar en la calculadora de Azure antes de cada cohorte):
  gpt-5-mini         entrada US$0,25 / 1M  · salida US$2,00 / 1M   [salida: HIPÓTESIS hasta verificar]
  text-embedding-3-small  US$0,02 / 1M (azurespeed.com, 13-nov-2026)
"""
from __future__ import annotations

import os

DEFAULTS = {
    "chat": {"in": 0.25, "out": 2.00},
    "embeddings": {"in": 0.02, "out": 0.0},
}


def precios(kind: str) -> dict[str, float]:
    """Precio por millón de tokens para 'chat' o 'embeddings'. Variables: PRICE_CHAT_IN, PRICE_CHAT_OUT, PRICE_EMB_IN."""
    base = dict(DEFAULTS.get(kind, {"in": 0.0, "out": 0.0}))
    env = {"chat": ("PRICE_CHAT_IN", "PRICE_CHAT_OUT"), "embeddings": ("PRICE_EMB_IN", None)}.get(kind, (None, None))
    if env[0] and os.getenv(env[0]):
        base["in"] = float(os.environ[env[0]])
    if env[1] and os.getenv(env[1]):
        base["out"] = float(os.environ[env[1]])
    return base


def costo(prompt_tokens: int, completion_tokens: int, kind: str = "chat") -> float:
    """US$ de una llamada: (entrada × precio_in + salida × precio_out) / 1.000.000, redondeado a 6 decimales."""
    p = precios(kind)
    return round((prompt_tokens * p["in"] + completion_tokens * p["out"]) / 1_000_000, 6)
