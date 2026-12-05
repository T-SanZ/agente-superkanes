"""Pregúntale al agente con herramientas:  python -m agent.ask_tools "¿El 8 de diciembre hay clase?" [--trace]"""
from __future__ import annotations

import argparse

from agent.config import Settings
from agent.llm import make_client
from agent.tool_loop import run_tools
from tools.base import Registry
from tools.calendario import PROXIMA_SESION
from tools.festivos import FESTIVOS


def default_registry() -> Registry:
    return Registry().add(PROXIMA_SESION).add(FESTIVOS)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Agente con herramientas")
    p.add_argument("question")
    p.add_argument("--trace", action="store_true", help="muestra cada herramienta que pidió el modelo")
    a = p.parse_args(argv)
    s = Settings.from_env()
    run = run_tools(make_client(s), s.chat_deployment, a.question, default_registry(),
                    reasoning_effort=s.reasoning_effort)
    if a.trace:
        for i, c in enumerate(run.calls, start=1):
            print(f"  🔧 {i}. {c.name}({c.arguments})\n     → {c.output[:200]}")
        print(f"  vueltas al modelo: {run.steps} · tokens: {run.prompt_tokens} entrada + {run.completion_tokens} salida\n")
    print(run.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
