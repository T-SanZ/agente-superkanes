# Lumen Innovations · Bootcamp AI Agents & Cloud

## Superkanes: asistente clínico bibliográfico

El flujo de apoyo veterinario está en [clinical/README.md](clinical/README.md). Arranque: `python -m clinical.run` (puerto local 8001), después de `python -m clinical.ingest`. Usa el corpus público veterinario, citas comprobadas y advertencia de incertidumbre; no consulta historias privadas ni guarda casos. La aplicación del curso descrita abajo se conserva como referencia separada.

Proyecto integrador: cada equipo construye **un** asistente institucional que crece sesión a sesión hasta quedar desplegado en Azure.

## Arranque en 6 pasos

```bash
git clone <url-que-te-da-el-instructor> lumen-agent && cd lumen-agent
python3.11 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                  # Windows: copy .env.example .env  → y llénalo
python check_setup.py                 # debe terminar en TODO EN VERDE
```

¿Python o Git rotos en tu máquina? Abre el repo en **GitHub Codespaces** (botón *Code → Codespaces*): trae todo instalado.

## Qué hay en cada carpeta

| Carpeta | Para qué | Sesión |
|---|---|---|
| `agent/` | el agente: cliente LLM, system prompt, memoria | 1, 5 |
| `app/` | API FastAPI que se despliega | 3 |
| `rag/` | embeddings, chunking y base vectorial | 2, 3, 7 |
| `tools/` | herramientas que el agente puede llamar | 4 |
| `eval/` | evaluación y red-team | 6 |
| `infra/` | scripts de despliegue en Azure | 3, 7, 8 |
| `docs/` | guías de cada lab | todas |

## Ramas de checkpoint

Si te atrasas, salta al punto de partida de la sesión:

```bash
git fetch && git switch s3-start     # ejemplo: arrancar la Sesión 3 desde cero
```

`sN-start` = el código con el que arranca la sesión N · `sN-end` = la solución de referencia.

## Pruebas

```bash
pytest                    # la plantilla: siempre en verde
pytest tests/lab1         # tu Lab 1: en rojo al empezar, en verde al terminar
```

## Reglas

- **Nunca** subas `.env` a Git.
- Toda llamada al modelo cuesta. Usa `/tokens` en el chat para ver cuánto llevas.
- Guía del Lab 1: [`docs/lab1.md`](docs/lab1.md).

## Nuestro asistente · S8 (rúbrica R8)

> Ejemplo de referencia con el agente del instructor. Cada equipo escribe el suyo.

### Arquitectura

```
cliente ──POST /chat (RAG)──────────────► rag.answer ──► VectorStore ──► Chroma (data/chroma/)
        └─POST /agent (thread_id)──► grafo LangGraph ──► herramientas: buscar_documentos · festivos · próxima sesión
                                          │                         └─ checkpointer (memoria por thread_id)
                                          └──► Azure OpenAI (chat + embeddings), llave como secreto de la Container App
observabilidad: cada petición → traza (obs/) → 1 línea JSON en los logs + headers X-Cost-USD · /metrics
```

### Cómo correrlo

```bash
pip install -r requirements.txt
cp .env.example .env                       # endpoint, llave y deployments
python -m rag.ingest --store chroma        # reindexa: el mismo comando siempre (R3)
uvicorn app.main:app                       # http://127.0.0.1:8000/docs · /metrics
pytest -o addopts= tests                   # todo en verde
VECTOR_STORE=chroma bash infra/deploy.sh   # URL pública con /healthz
```

### Costo estimado

- Medido con `/metrics` y el header `X-Cost-USD` sobre las 15 preguntas de `eval/`: costo por pregunta a `/chat` ≈ US$0,0009 (p50, ~1.200 tokens de entrada y 300 de salida) · se actualiza con el número de `/metrics` el día de la demo.
- Precios usados (obs/costo.py): gpt-5-mini US$0,25 entrada / US$2,00 salida por millón; embeddings US$0,02 por millón. Consultados para el bootcamp (nov-2026); se cambian con PRICE_CHAT_IN / PRICE_CHAT_OUT sin tocar código.
- Día de demo (300 preguntas) ≈ 300 × costo p50 + `min-replicas=1` de 13:00 a 17:00.

## Extractor bibliográfico independiente para Superkanes

En [`veterinary-dataset/`](veterinary-dataset/README.md) está el recolector de casos publicados de perros y gatos desde Europe PMC (objetivo inicial: 50 documentos CC BY/CC0). Conserva PDF, texto por página y JSONL con trazabilidad. Usa su propio entorno Python y no alimenta automáticamente el RAG ni accede a historias de pacientes.
