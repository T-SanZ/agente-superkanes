# Lab 7 · Tu RAG con una base vectorial de verdad · Sesión 7 · 180'

| Ficha | |
|---|---|
| Tipo | Aprende + Construye · 60 % de lab |
| Rama de inicio → fin | `s7-start` → `s7-end` (`s7-start` ya trae la Sesión 6 resuelta) |
| Entregable | `/chat` responde desde Chroma (`VECTOR_STORE=chroma`) + `eval/comparacion.md` con JSON vs Chroma y tu decisión en una línea |
| Rúbrica | R3 Base vectorial (10: índice detrás del puerto `VectorStore`, reindexación con un comando) · R4 RAG (el mismo puntaje en el set de 15) |

## Lo que vas a aprender

Al terminar podrás:
1. **Explicar** qué resuelve una base vectorial frente al índice JSON: persistencia, búsqueda aproximada (HNSW) y filtros por metadatos.
2. **Implementar** `ChromaStore` detrás del puerto `VectorStore` sin tocar el agente.
3. **Comparar** dos bases vectoriales con el mismo set de 15 preguntas y **decidir** con el número.

## Escenario

Desde la Sesión 2 su índice es un archivo JSON que se carga entero en memoria y se recorre completo en cada pregunta. Con 5 documentos sirve; con 5.000, no. Hoy el asistente pasa a una base vectorial de verdad, y lo hace sin que el agente se entere.

## Conceptos

### 1 · Qué le falta al JSON

| | `InMemoryStore` (JSON, S2) | Base vectorial (Chroma, AI Search) |
|---|---|---|
| Dónde vive | Un archivo que se carga **entero** al arrancar | En disco o en un servicio; se consulta sin cargar todo |
| Cómo busca | Compara la pregunta contra **todos** los vectores (exacta, O(n)) | Índice **HNSW**: un grafo que salta a los vecinos probables (aproximada, mucho más rápida con muchos datos) |
| Filtros | Hay que programarlos | `where={"source": "faq.md"}` |
| Reindexar | Reescribir el archivo | `upsert`: el mismo id reemplaza, no duplica |

Con pocos documentos la respuesta es **la misma** (la prueba `test_base_misma_respuesta_que_el_json` lo demuestra). La diferencia aparece con volumen, con reinicios y con filtros.

### 2 · Puerto y adaptador

El agente nunca supo que el índice era un JSON: habla con el **puerto** `VectorStore` (`add`, `search`, `count`). Hoy se escribe un **adaptador** nuevo y se elige con una variable:

```
VECTOR_STORE=json      → InMemoryStore (data/index.json)
VECTOR_STORE=chroma    → ChromaStore   (data/chroma/)        ← tu lab
VECTOR_STORE=aisearch  → AISearchStore (Azure AI Search)     ← demo del instructor
```

`rag/stores.py` decide cuál abrir. `/chat`, `/agent` y `buscar_documentos` no cambian una línea.

### 3 · Lo mismo, como servicio gestionado: Azure AI Search

El instructor corre `VECTOR_STORE=aisearch` en vivo con el **mismo** puerto. Lo que cambia es quién opera la base: Azure guarda, escala y respalda; tú pagas por hora.

> **Experiencia de campo** · *documentación de Azure, consultada el 27-nov-2026:* el tier Free permite **1 servicio por suscripción, 3 índices y 50 MB**. Seis equipos en una sola suscripción no caben en Free; por eso hoy AI Search es demo y Chroma es el lab de todos.
>
> **Experiencia de campo** · *cohorte 1, Sesión 2:* Chroma se sacó del lab de S2 porque su instalación pesa (descarga dependencias grandes) y en Windows fallaba. Si `pip install -r requirements.txt` se demora o falla, trabaja en **Codespaces** (ya probado el 20-nov).

## Laboratorio

| # | Nivel | Qué haces | Prueba / resultado esperado |
|---|---|---|---|
| P1 | — | `git fetch && git checkout s7-start` · `pip install -r requirements.txt` | `python -c "import chromadb"` sin error |
| P2 | BASE 1 | `ChromaStore.add` con `upsert` (Chroma no acepta `None` en metadatos: página 0) | `pytest tests/lab7 -k "add or reindexar"` |
| P3 | BASE 2 | `ChromaStore.count` | |
| P4 | BASE 3 | `ChromaStore.search`: `score = 1 - distancia`, colección vacía → `[]`, `k` ≤ `count()` | `pytest tests/lab7 -k base` → **8 passed** |
| P5 | — | `python -m rag.ingest --store chroma` · en `.env`: `VECTOR_STORE=chroma` · `uvicorn app.main:app` y pregunta en `/chat` | Respuesta con fuentes, igual que antes |
| P6 | RETO 1 | Filtro `source` en `search` (`where=`) | `pytest tests/lab7 -k filtro` |
| P7 | RETO 2 | `comparar()` en `eval/comparar.py` → `python -m eval.comparar` | `pytest tests/lab7 -k reto` → **2 passed** · `eval/comparacion.md` con tu decisión |
| P8 | EXTRA | `/healthz` dice qué base usa (`"store": "chroma"`); con `deep`, `chunks` (sin índice se reporta el error, no 503) · redeploy con `VECTOR_STORE=chroma bash infra/deploy.sh` | `pytest tests/lab7 -k extra` y `pytest tests/lab3` sigue verde · `curl <url>/healthz?deep=true` muestra `chunks` |

## Paso a producción

- El índice de Chroma (`data/chroma/`) se construye **antes** del build y viaja en la imagen (`COPY data ./data`), igual que el JSON. `infra/deploy.sh` revisa que exista el de tu `VECTOR_STORE`.
- La imagen pesa más con `chromadb`: el primer build tarda más. Mídelo y anótalo en el README (R8 pide el costo).
- Con AI Search el índice **no** viaja en la imagen: vive en el servicio y la app solo necesita la llave (como secreto).

## Quiz

5 preguntas al final; una repasa la similitud coseno de la Sesión 2.

## Reto y tarea

- **Reto:** con `--size` y `--overlap` distintos, ¿cuál base reindexa más rápido tu corpus? Trae el número.
- **Tarea para el sábado 28 (S8):** abre la rúbrica R1–R8 y marca para tu equipo Cumple, Parcial o No cumple en cada requisito. Mañana a las 09:35 se cierra la brecha más grande.

## Sigue aprendiendo

- Microsoft · *Generative AI for Beginners*, lección 15: [RAG and Vector Databases](https://github.com/microsoft/generative-ai-for-beginners/tree/main/15-rag-and-vector-databases)
- Chroma · [documentación](https://docs.trychroma.com)
- Microsoft Learn · [Vector search in Azure AI Search](https://learn.microsoft.com/azure/search/vector-search-overview)

## Solución

Rama `s7-end`.
