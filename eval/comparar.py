"""Lab 7 RETO 2 · el mismo set de 15 preguntas contra DOS bases vectoriales y se decide con el número.

    python -m eval.comparar            # json vs chroma (necesita los dos índices)

Escribe eval/comparacion.md con una fila por base y la diferencia. Guía: docs/lab7.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from eval.run import PREGUNTAS, evaluar, resumen

METRICAS = ("hit@k", "citas", "abstencion", "ms_mediana")


# ---------- RETO 2 ----------
def comparar(preguntas: list[dict], stores: dict, embedder, client, deployment: str, k: int = 4,
             reasoning_effort: str | None = None) -> dict[str, dict]:
    """Corre `evaluar` con CADA store y devuelve {nombre: resumen(filas)}.

    Ejemplo de salida: {"json": {"n": 15, "hit@k": 93.3, ...}, "chroma": {"n": 15, "hit@k": 93.3, ...}}
    """
    return {name: resumen(evaluar(preguntas, store, embedder, client, deployment, k=k,
                                  reasoning_effort=reasoning_effort))
            for name, store in stores.items()}


def comparacion_md(res: dict[str, dict], team: str) -> str:
    """Tabla: una fila por base, una columna por métrica, y una fila final con la diferencia (2.ª − 1.ª)."""
    names = list(res)
    lines = [f"# JSON vs Chroma · {team}", "", "| Base | " + " | ".join(METRICAS) + " |",
             "|---|" + "---|" * len(METRICAS)]
    lines += [f"| {n} | " + " | ".join(str(res[n].get(m)) for m in METRICAS) + " |" for n in names]
    if len(names) >= 2:
        a, b = res[names[0]], res[names[1]]
        diff = [round(b[m] - a[m], 1) if isinstance(a.get(m), (int, float)) and isinstance(b.get(m), (int, float))
                else "—" for m in METRICAS]
        lines.append(f"| diferencia ({names[1]} − {names[0]}) | " + " | ".join(str(d) for d in diff) + " |")
    lines += ["", "**Decisión del equipo (1 línea, con el número):** "]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    from agent.config import Settings
    from agent.llm import make_client
    from rag.embeddings import AzureEmbedder
    from rag.stores import open_store

    ap = argparse.ArgumentParser(description="Compara dos bases vectoriales con el set fijo")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--stores", nargs=2, default=["json", "chroma"])
    a = ap.parse_args(argv)
    s = Settings.from_env()
    client = make_client(s)
    preguntas = json.loads(Path(PREGUNTAS).read_text(encoding="utf-8"))
    res = comparar(preguntas, {n: open_store(n) for n in a.stores}, AzureEmbedder(client, s.embeddings_deployment),
                   client, s.chat_deployment, k=a.k, reasoning_effort=s.reasoning_effort)
    out = Path(__file__).with_name("comparacion.md")
    out.write_text(comparacion_md(res, s.team_name), encoding="utf-8")
    for n, r in res.items():
        print(f"{s.team_name} [{n}]: hit@{a.k} {r['hit@k']}% · citas {r['citas']}% · abstención {r['abstencion']}% · {r['ms_mediana']} ms")
    print(f"(detalle: {out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
