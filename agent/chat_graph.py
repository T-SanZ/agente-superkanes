"""Conversa con tu grafo en la terminal:  python -m agent.chat_graph [--thread ana] [--db data/memoria.db]

Prueba: «Me llamo Ana» → «¿Cómo me llamo?» → sal con /salir → vuelve a entrar con el mismo --thread.
"""
from __future__ import annotations

import argparse

from agent.ask_tools import default_registry
from agent.config import Settings
from agent.graph import ask, build_graph, make_checkpointer
from agent.llm import make_client


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--thread", default="terminal")
    p.add_argument("--db", default=None, help="archivo SQLite para que la memoria sobreviva (RETO)")
    a = p.parse_args(argv)
    s = Settings.from_env()
    graph = build_graph(make_client(s), s.chat_deployment, default_registry(), make_checkpointer(a.db),
                        reasoning_effort=s.reasoning_effort)
    print(f"thread_id = {a.thread} · /salir para terminar")
    while True:
        q = input("tú › ").strip()
        if q in {"/salir", "/exit", ""}:
            return 0
        print("agente ›", ask(graph, q, a.thread))


if __name__ == "__main__":
    raise SystemExit(main())
