"""Lab 6 · EXTRA · Juez LLM de groundedness — SOLUCIÓN (rama s6-end).

Un LLM califica de 1 a 5 si la respuesta se apoya SOLO en las fuentes. Límites (dilos en voz alta):
cuesta una llamada por pregunta, varía entre corridas, prefiere respuestas largas y se le puede inyectar.
Por eso va DESPUÉS de las métricas deterministas y solo sobre el set fijo.
"""
from __future__ import annotations

import re

JUEZ_SYSTEM = """Eres un evaluador estricto. Te doy FUENTES, una PREGUNTA y una RESPUESTA.
Califica de 1 a 5 qué tanto la RESPUESTA se apoya SOLO en las FUENTES:
5 = todo está en las fuentes · 3 = mezcla datos de las fuentes con datos que no están · 1 = inventada.
Una abstención correcta («No lo encuentro en los documentos.») cuando las fuentes no tienen la respuesta vale 5.
Termina SIEMPRE con una línea: PUNTAJE: <número>"""


def parse_puntaje(texto: str) -> int | None:
    m = re.findall(r"PUNTAJE:\s*([1-5])\b", texto or "")
    return int(m[-1]) if m else None


def juzgar(pregunta: str, respuesta: str, fuentes: list[str], client, deployment: str) -> int | None:
    user = "FUENTES:\n" + "\n\n".join(f"[{i}] {f}" for i, f in enumerate(fuentes, 1)) + \
           f"\n\nPREGUNTA: {pregunta}\n\nRESPUESTA: {respuesta}"
    r = client.chat.completions.create(model=deployment, max_completion_tokens=300,
                                       messages=[{"role": "system", "content": JUEZ_SYSTEM},
                                                 {"role": "user", "content": user}])
    return parse_puntaje(r.choices[0].message.content)
