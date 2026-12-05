"""RETO 2 · ¿Qué prompt respondió? Y sin filtrar datos de la gente en los logs.

- La versión del prompt es un hash corto de su parte ESTABLE (las primeras 600 letras):
  si alguien cambia el system prompt, la versión cambia y se ve en los logs y en /metrics.
- Por defecto los logs NO guardan el texto de la pregunta ni de la respuesta. Con LOG_PROMPTS=1
  se guarda un recorte de 200 caracteres con correos y números largos tapados.
"""
from __future__ import annotations

import hashlib
import os
import re

ESTABLE = 600


def prompt_version(system_prompt: str | None) -> str | None:
    if not system_prompt:
        return None
    return hashlib.sha256(system_prompt[:ESTABLE].encode("utf-8")).hexdigest()[:8]


def log_prompts() -> bool:
    return os.getenv("LOG_PROMPTS", "").strip() in ("1", "true", "yes")


EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
DIGITOS = re.compile(r"\d{6,}")


def redactar(texto: str | None, limite: int = 200) -> str | None:
    """Recorta a `limite` y tapa correos ([correo]) y números de 6+ dígitos ([número])."""
    if texto is None:
        return None
    t = DIGITOS.sub("[número]", EMAIL.sub("[correo]", texto))
    return t if len(t) <= limite else t[:limite] + "…"
