"""Corre el set fijo contra tu RAG y escribe el reporte:  python -m eval.run [--k 4] [--juez] [--store chroma]

Sale: una tabla por pregunta en eval/reporte.md y una línea para pegar en el chat (leaderboard).
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from agent.config import Settings
from agent.llm import make_client
from eval.metricas import abstencion_correcta, cita_valida, hit_at_k, porcentaje
from rag.answer import answer
from rag.embeddings import AzureEmbedder
from rag.ingest import INDEX
from rag.store import InMemoryStore
from rag.stores import KINDS, open_store, store_kind

PREGUNTAS = Path(__file__).with_name("preguntas.json")


def evaluar(preguntas: list[dict], store, embedder, client, deployment: str, k: int = 4,
            reasoning_effort: str | None = None, juez: bool = False) -> list[dict]:
    filas = []
    for p in preguntas:
        t0 = time.perf_counter()
        r = answer(p["pregunta"], store, embedder, client, deployment, k=k, reasoning_effort=reasoning_effort)
        ms = round((time.perf_counter() - t0) * 1000)
        recuperadas = [h.chunk.citation for h in r.hits]
        fila = {"id": p["id"], "pregunta": p["pregunta"], "esperada": p["fuente"], "recuperadas": recuperadas,
                "respuesta": r.text, "ms": ms,
                "hit": hit_at_k(recuperadas, p["fuente"]),
                "cita": None if r.abstained else cita_valida(r.text, len(r.hits)),
                "abstencion": abstencion_correcta(r.text, p["fuente"])}
        if juez:
            from eval.juez import juzgar
            fila["juez"] = juzgar(p["pregunta"], r.text, [h.chunk.text for h in r.hits], client, deployment)
        filas.append(fila)
    return filas


def resumen(filas: list[dict]) -> dict:
    out = {"n": len(filas), f"hit@k": porcentaje([f["hit"] for f in filas]),
           "citas": porcentaje([f["cita"] for f in filas]),
           "abstencion": porcentaje([f["abstencion"] for f in filas]),
           "ms_mediana": sorted(f["ms"] for f in filas)[len(filas) // 2] if filas else None}
    jueces = [f["juez"] for f in filas if f.get("juez")]
    if jueces:
        out["juez"] = round(sum(jueces) / len(jueces), 2)
    return out


def reporte_md(filas: list[dict], res: dict, team: str) -> str:
    ok = {True: "✅", False: "❌", None: "—"}
    lines = [f"# Reporte de evaluación · {team}", "", "| Métrica | Valor |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in res.items()]
    lines += ["", "| id | pregunta | esperada | hit@k | cita | abstención | ms |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {f['id']} | {f['pregunta']} | {f['esperada'] or '(abstenerse)'} | {ok[f['hit']]} | {ok[f['cita']]} "
              f"| {ok[f['abstencion']]} | {f['ms']} |" for f in filas]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evalúa tu RAG con el set fijo")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--juez", action="store_true", help="EXTRA: agrega el juez LLM (cuesta 1 llamada más por pregunta)")
    ap.add_argument("--preguntas", default=str(PREGUNTAS))
    ap.add_argument("--store", choices=KINDS, default=None, help="S7: json | chroma | aisearch")
    a = ap.parse_args(argv)
    s = Settings.from_env()
    client = make_client(s)
    kind = store_kind(a.store)
    store = InMemoryStore.load(INDEX) if kind == "json" else open_store(kind)
    filas = evaluar(json.loads(Path(a.preguntas).read_text(encoding="utf-8")), store,
                    AzureEmbedder(client, s.embeddings_deployment), client, s.chat_deployment, k=a.k,
                    reasoning_effort=s.reasoning_effort, juez=a.juez)
    res = resumen(filas)
    Path(__file__).with_name("reporte.md").write_text(reporte_md(filas, res, s.team_name), encoding="utf-8")
    print(f"{s.team_name} [{kind}]: hit@{a.k} {res['hit@k']}% · citas {res['citas']}% · abstención {res['abstencion']}%"
          + (f" · juez {res['juez']}/5" if "juez" in res else "") + "   (detalle: eval/reporte.md)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
