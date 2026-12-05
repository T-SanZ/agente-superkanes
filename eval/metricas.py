"""Lab 6 · Métricas deterministas — SOLUCIÓN (rama s6-end).

Antes de pedirle a un LLM que califique, mide lo que se puede medir con código: es gratis,
es reproducible y no se equivoca distinto cada vez (Hamel Husain: «mira tus datos primero»).

  hit@k              ¿la fuente esperada salió entre los k recuperados?      → falla de BÚSQUEDA
  cita válida        ¿la respuesta cita [n] y cada n existe?                  → falla de GENERACIÓN
  abstención         ¿se abstuvo justo cuando debía (y solo entonces)?         → honestidad
"""
from __future__ import annotations

import re

from rag.answer import NOT_FOUND


# ---------- BASE 1 ----------
def hit_at_k(recuperadas: list[str], esperada: str | None) -> bool | None:
    """True si la fuente esperada está entre las recuperadas. None si la pregunta no tiene fuente
    (es de las que deben abstenerse: hit@k no aplica). Compara por nombre de archivo:
    «reglamento.pdf, p. 3» cuenta como «reglamento.pdf»."""
    if esperada is None:
        return None
    return any(r.split(",")[0].strip() == esperada for r in recuperadas)


# ---------- BASE 2 ----------
def cita_valida(respuesta: str, n_fuentes: int) -> bool:
    """True si hay al menos una cita [n] y TODAS están entre 1 y n_fuentes."""
    nums = [int(n) for n in re.findall(r"\[(\d+)\]", respuesta)]
    return bool(nums) and all(1 <= n <= n_fuentes for n in nums)


# ---------- BASE 3 ----------
def abstencion_correcta(respuesta: str, esperada: str | None) -> bool:
    """Si no hay fuente esperada, debe abstenerse. Si la hay, NO debe abstenerse."""
    se_abstuvo = respuesta.strip().startswith(NOT_FOUND)
    return se_abstuvo if esperada is None else not se_abstuvo


def porcentaje(valores: list[bool | None]) -> float | None:
    """% de True ignorando los None (las métricas que no aplican)."""
    v = [x for x in valores if x is not None]
    return round(100 * sum(v) / len(v), 1) if v else None
