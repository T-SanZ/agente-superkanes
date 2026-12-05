# Lab 2 · Tu agente lee documentos (RAG) · 140 minutos

**Objetivo:** tu agente responde preguntas sobre documentos y **cita la fuente** de cada respuesta.
**Entregable:** `pytest tests/lab2 -k base` en verde y `python -m rag.ask "…"` que responde con citas sobre los documentos de tu equipo.

```
documentos ─► chunks ─► embeddings ─► índice ─► top-k ─► prompt con fuentes ─► respuesta con [1] [2]
 loader.py    chunker.py  embeddings.py  store.py   store.py     answer.py            tu Agent del Lab 1
```

Trabajas en cuatro funciones marcadas con `# ---------- BASE N ----------`. Todo lo demás ya viene resuelto.

---

## 0 · Preparación (25') — todos, antes de programar

1. **Ponte en la rama de hoy.** Trae el agente del Lab 1 ya resuelto, así que no importa cómo te fue el viernes.
   ```bash
   git fetch origin
   git stash            # solo si tenías cambios propios
   git switch s2-start
   pip install -r requirements.txt     # agrega pypdf
   ```
   ¿Descargaste el ZIP? Descarga el ZIP de la rama `s2-start` y trabaja en esa carpeta. Copia tu `.env` viejo dentro de ella.
2. **Crea el deployment de embeddings** con la guía `docs/guia-embeddings.md` (10').
3. **Verifica:** `python check_setup.py` → la línea `Modelo de embeddings 'embeddings' responde (dimensión 1536)` en verde.

## 1 · BASE (65') — todos

| Paso | Archivo | Qué haces | Prueba |
|---|---|---|---|
| 1 | `rag/chunker.py` · `chunk_text` | Partir el texto en ventanas de `size` caracteres que se solapan `overlap` | `pytest tests/lab2 -k chunk` |
| 2 | `rag/embeddings.py` · `cosine` | Similitud coseno = producto punto / (norma × norma) | `pytest tests/lab2 -k cosine` |
| 3 | `rag/store.py` · `search` | Comparar la pregunta contra todos los vectores y devolver los k mejores | `pytest tests/lab2 -k search` |
| 4 | `rag/answer.py` · `build_user_message` | Armar las fuentes numeradas `[1] (archivo, p. 3)` y la pregunta al final | `pytest tests/lab2 -k base` |

**Pruébalo con el corpus del curso** (ya viene en `data/corpus-ejemplo/`):
```bash
python -m rag.ingest data/corpus-ejemplo
python -m rag.ask "¿Qué significa el error 429?"
python -m rag.ask "¿Quién ganó el mundial de 2022?"     # debe abstenerse
```

**Ahora con los documentos de tu equipo:** cópialos a `data/equipo/` y corre `python -m rag.ingest` (sin argumentos indexa el corpus del curso y el tuyo). Haz 3 preguntas cuya respuesta sepas.

**Pregunta para pensar:** usa `--chunks` para ver qué recuperó. Cuando la respuesta sale mal, ¿falló la recuperación o la generación?

## 2 · RETO (30') — si terminaste BASE

5. `rag/compare.py` · `hit_rate`: la fracción de preguntas cuya fuente esperada sale en el top-k.
   - Prueba: `pytest tests/lab2 -k reto`
6. Escribe 5 preguntas sobre **tus** documentos en `data/preguntas.json` (con el archivo que tiene la respuesta) y compara:
   ```bash
   python -m rag.compare --sizes 300 800 1500
   ```
   ¿Qué tamaño gana en **tus** documentos? Escríbelo en el chat con el número: `Equipo N: 800 → 80 %`.

## 3 · EXTRA (20') — si terminaste RETO

7. `rag/hybrid.py` · `keyword_search` y `rrf`: búsqueda por palabras clave y fusión de rankings.
   - Prueba: `pytest tests/lab2 -k extra`
   - Busca un código, una sigla o un número exacto de tus documentos: ahí la búsqueda vectorial suele fallar y la híbrida no.

---

## Si te trabas

| Síntoma | Qué hacer |
|---|---|
| `NotImplementedError` | Te falta un `TODO` del paso que dice el error |
| `No hay índice en data/index.json` | Corre primero `python -m rag.ingest` |
| `404` en embeddings | `EMBEDDINGS_DEPLOYMENT` debe ser el **nombre del deployment** (`embeddings`), no el del modelo |
| `[AVISO] … no tiene texto (¿escaneado?)` | Ese PDF es una imagen: cámbialo por uno con texto |
| Responde «No lo encuentro…» y sí está | Mira `--chunks`: si el chunk correcto no salió, sube `--k` o cambia `--size` y reindexa |
| Cambiaste de modelo de embeddings | Reindexa: vectores de modelos distintos no se pueden comparar |
| Quedé muy atrás | `git stash && git switch s2-end` y lee la solución |

**Tarea para la Sesión 3 (esta tarde):** tus documentos ya indexados en `data/equipo/` y 5 preguntas en `data/preguntas.json`. En la tarde los exponemos como API y los desplegamos.
