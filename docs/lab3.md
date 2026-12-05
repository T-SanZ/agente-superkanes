# Lab 3 · Tu RAG como API (y su primer viaje a la nube) · 110 minutos

**Objetivo:** cualquier programa (una web, un bot, otro equipo) puede preguntarle a tu agente por HTTP.
**Entregable:** `pytest tests/lab3 -k base` en verde y tu API respondiendo en `http://127.0.0.1:8000/docs` con **tus** documentos.

```
cliente ──POST /chat {"question": "…"}──► FastAPI (app/main.py) ──► rag.ask() (Lab 2) ──► {"answer": "…", "sources": [...]}
                                             │ valida (422)             │ sin índice → 503
                                             └ GET /healthz             └ Azure OpenAI (chat + embeddings)
```

Trabajas en `app/main.py`, en los bloques marcados `# ---------- BASE N ----------`. Lo demás viene hecho:
`app/deps.py` carga la configuración, el cliente y el índice **una sola vez** y se los entrega a `/chat` con `Depends(...)`.

---

## 0 · Preparación (10')

```bash
git fetch origin
git stash                 # solo si tenías cambios propios
git switch s3-start
pip install -r requirements.txt
python -m rag.ingest      # vuelve a crear data/index.json con data/corpus-ejemplo + data/equipo
```

¿ZIP? Descarga el de la rama `s3-start` y copia dentro tu `.env` **y tu carpeta `data/equipo/`**.

## 1 · BASE (60') — todos

| Paso | Bloque en `app/main.py` | Qué haces | Prueba |
|---|---|---|---|
| 1 | `ChatRequest` | `question` de 1 a 1000 caracteres y `k` entre 1 y 10 (default 4) con `Field(...)` | `pytest tests/lab3 -k validates` |
| 2 | `chat()` | Llamar `rag.ask(req.question, k=req.k)` y devolver `ChatResponse(answer=…)` | `pytest tests/lab3 -k answers` |
| 3 | `index_missing` | Convertir `FileNotFoundError` en **503** con un `detail` que diga `python -m rag.ingest` | `pytest tests/lab3 -k 503` |

Al final: `pytest tests/lab3 -k base` → 4 en verde. La cuarta, `stateless`, comprueba que dos requests seguidos no comparten memoria: cada uno llega con una sola pregunta.

**Pruébalo de verdad:**
```bash
uvicorn app.main:app --reload
```
Abre `http://127.0.0.1:8000/docs` → `POST /chat` → *Try it out* → `{"question": "una pregunta de tus documentos"}` → *Execute*.
Prueba también una pregunta que **no** esté en tus documentos: debe decir «No lo encuentro en los documentos.» y nada más.

> **¿Por qué 422 y 503 y no 500?** El código le dice al cliente **de quién es la culpa**. 422 = pediste mal (corrige tu request). 503 = el servicio no está listo (reintenta luego o avisa al operador). 500 = el programador se equivocó. Un 500 por un índice faltante esconde un problema de operación detrás de uno de código.

## 2 · RETO (30')

1. **Fuentes en el JSON.** Llena `sources` con `{n, source, page, score}` por cada chunk recuperado, en orden. Si el agente se abstuvo (`result.abstained`), `sources` va vacío. → `pytest tests/lab3 -k sources` y `-k abstention`
2. **`/healthz?deep=true`.** Además de «estoy vivo», prueba el modelo con un `ping` corto. Si responde: `"model": "ok"` y 200. Si no: `"status": "degraded"`, `"model": "error: <TipoDeError>"` y **503**. → `pytest tests/lab3 -k healthz`

> ¿Por qué no hacer siempre el chequeo profundo? Porque Azure llama a `/healthz` cada pocos segundos: cada llamada gastaría tokens. El chequeo profundo es para un humano o un monitor que pregunta de vez en cuando.

## 3 · EXTRA (20')

**Un log que se pueda leer en la nube.** Agrega un middleware que:
- ponga `X-Request-ID` en cada respuesta (respeta el que venga en el request; si no hay, genera uno),
- escriba **una** línea JSON por request en el logger `lumen.access`: `{"rid", "method", "path", "status", "ms"}`.

→ `pytest tests/lab3 -k extra`. En Container Apps esas líneas son las que ves con `az containerapp logs show`: con el `rid` encuentras el request exacto que falló.

## 4 · Paso a producción (demo del instructor; ustedes lo hacen en la Sesión 4)

```bash
az login
bash infra/deploy.sh
```

| Paso | Qué pasa |
|---|---|
| Revisión | Azure CLI, sesión, proveedores `Microsoft.App`, y que exista `data/index.json` |
| Build en Azure | `az containerapp up --source .` sube el código y Azure construye la imagen con el `Dockerfile` (no necesitas Docker) |
| Secreto | La llave de Azure OpenAI va como **secreto** (`secretref:`), nunca como variable visible |
| Tope | Réplicas 0–1: si nadie llama, escala a cero y no consume cómputo |
| Prueba | `/healthz` y `/healthz?deep=true` sobre la URL pública |

**Qué cambia en la nube:** no hay `.env` (la configuración llega por variables de entorno y secretos), el índice viaja **dentro** de la imagen, y si el contenedor se cae lo sabes por los **logs**, no por tu terminal.

> **Ojo con lo que publicas:** la URL es pública. Si `data/equipo/` tiene información que no debe salir de tu institución, no la despliegues: usa el corpus del curso.

> **Experiencia de campo — [HIPÓTESIS hasta la prueba del instructor]:** la primera vez, `az containerapp up` registra proveedores y crea registro + entorno: se espera 5–10 min. Con Azure for Students, crear recursos en regiones no permitidas falla con `RequestDisallowedByAzure` (medido el 13-nov con Azure OpenAI): el script usa la región de tu grupo de recursos.

## Si algo falla

| Síntoma | Causa | Arreglo |
|---|---|---|
| `POST /chat` → 503 «No hay índice» | No corriste la ingesta en esta rama | `python -m rag.ingest` |
| 422 con `"type": "missing"` | El JSON no trae `question` | Body: `{"question": "…"}` |
| 500 en `/chat` | Error en tu código | Mira la terminal de `uvicorn`: el traceback dice la línea |
| `Address already in use` | Ya hay un uvicorn corriendo | Ciérralo (Ctrl+C) o `--port 8001` |
| `/healthz?deep=true` → `AuthenticationError` | Llave mala | Revisa `.env` · `python check_setup.py` |
| `/healthz?deep=true` → `NotFoundError` | Nombre de deployment distinto | `CHAT_DEPLOYMENT` idéntico al de Foundry (mayúsculas incluidas) |

## Sigue aprendiendo

- Microsoft · *Generative AI for Beginners* — lección «Building Low Code AI Applications» y «Building Search Applications»: https://github.com/microsoft/generative-ai-for-beginners
- FastAPI · *First steps* y *Handling errors*: https://fastapi.tiangolo.com/tutorial/
- Azure · `az containerapp up`: https://learn.microsoft.com/azure/container-apps/containerapp-up
