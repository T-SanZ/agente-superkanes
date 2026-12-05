"""API clínica independiente: no monta las rutas del bootcamp."""
from __future__ import annotations
import json
import logging
import os
import threading
import time
import uuid
from collections import deque
from functools import lru_cache
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field
from openai import OpenAIError
from agent.config import Settings
from agent.llm import make_client
from clinical.auth import authorize, credentials, upstream
from clinical.config import ClinicalSettings
from clinical.retrieval import Retriever
from clinical.schemas import Case, Consultation, StrictModel
from clinical.service import ClinicalService
from clinical.chat import ChatRequest, chat
from obs.traza import abrir, instrumentar, linea_log
from obs.metricas import resumen_metricas

app = FastAPI(title='Superkanes · Apoyo clínico bibliográfico', docs_url=None, redoc_url=None, openapi_url=None)
log = logging.getLogger('superkanes.clinical')
for name in ('httpx', 'httpcore', 'openai'):
    logging.getLogger(name).setLevel(logging.WARNING)
metrics = deque(maxlen=1000)
slots = threading.BoundedSemaphore(2)
demo_requests = deque()
demo_lock = threading.Lock()
service_lock = threading.Lock()

def authorize_demo():
    if os.getenv('CLINICAL_PUBLIC_DEMO_ENABLED', 'false').lower() != 'true':
        raise HTTPException(404, 'Demostración no habilitada')
    with demo_lock:
        now = time.monotonic()
        while demo_requests and demo_requests[0] <= now - 60:
            demo_requests.popleft()
        if len(demo_requests) >= 20:
            raise HTTPException(429, 'La demostración alcanzó su límite. Reintenta en un minuto.')
        demo_requests.append(now)

@lru_cache
def _get_service_cached() -> ClinicalService:
    s = Settings.from_env()
    if not s.endpoint or not s.api_key:
        raise HTTPException(503, 'Proveedor del modelo no configurado')
    client = instrumentar(make_client(s))
    return ClinicalService(Retriever(ClinicalSettings.from_env(), client, s.embeddings_deployment),
                           client, s.chat_deployment, s.reasoning_effort)

def get_service() -> ClinicalService:
    # Health probes and initial requests must not initialize Chroma concurrently.
    with service_lock:
        return _get_service_cached()

@app.middleware('http')
async def private_response(request: Request, call_next):
    trace = abrir(uuid.uuid4().hex[:12], request.url.path)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    if request.url.path in {'/clinical/consultations', '/clinical/chat', '/demo/chat'}:
        line = linea_log(trace, response.status_code)
        metrics.append(line)
        response.headers['X-Request-ID'] = trace.rid
        response.headers['X-Cost-USD'] = str(line['costo_usd'])
        response.headers['X-Latency-MS'] = str(line['ms'])
        log.info(json.dumps(line))
    return response

@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse(status_code=422, content={'detail': 'Revisa especie y longitud de los campos; no se admiten campos adicionales.'})

@app.post('/clinical/consultations', response_model=Consultation, dependencies=[Depends(authorize)])
def consultation(case: Case):
    if not slots.acquire(blocking=False):
        raise HTTPException(429, 'El asistente está ocupado; vuelve a intentarlo')
    try:
        return get_service().consult(case)
    except OpenAIError as exc:
        raise HTTPException(503, 'El proveedor no está disponible; no se generó una recomendación') from exc
    except (FileNotFoundError, KeyError, OSError) as exc:
        raise HTTPException(503, 'El corpus no está disponible; consulta al administrador') from exc
    except ValueError as exc:
        raise HTTPException(502, 'No se pudo validar la evidencia de la respuesta. No se publica como recomendación.') from exc
    finally:
        slots.release()

@app.get('/healthz')
def health():
    return {'status': 'ok', 'auth_mode': ClinicalSettings.from_env().auth_mode, 'clinical_memory': False}

@app.post('/clinical/chat', dependencies=[Depends(authorize)])
@app.post('/demo/chat', dependencies=[Depends(authorize_demo)])
def clinical_chat(body: ChatRequest):
    if not slots.acquire(blocking=False):
        raise HTTPException(429, 'El asistente está ocupado')
    try:
        return chat(get_service(), body)
    except OpenAIError as exc:
        raise HTTPException(503, 'Proveedor no disponible') from exc
    except (OSError, KeyError) as exc:
        raise HTTPException(503, 'Corpus no disponible') from exc
    except ValueError as exc:
        raise HTTPException(502, 'No se pudo validar la evidencia') from exc
    finally:
        slots.release()

@app.get('/readyz')
def ready():
    try:
        cfg, model = ClinicalSettings.from_env(), Settings.from_env()
        if not model.endpoint or not model.api_key:
            raise ValueError('Modelo no configurado')
        manifest = get_service().retriever.manifest
        if manifest['embedding_deployment'] != model.embeddings_deployment:
            raise ValueError('Deployment incompatible')
        return {'status': 'ready', 'corpus_version': manifest['version'], **manifest['counts'],
                'provider_checked': False}
    except Exception:
        return JSONResponse(status_code=503, content={'status': 'not_ready'})

@app.get('/metrics', dependencies=[Depends(authorize)])
def get_metrics():
    return resumen_metricas(list(metrics))

class Login(StrictModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)

@app.post('/session')
def login(body: Login):
    cfg = ClinicalSettings.from_env()
    if cfg.auth_mode != 'superkanes':
        raise HTTPException(404, 'Sesión no disponible en modo local')
    result = upstream(cfg, 'POST', '/auth/login', body={**body.model_dump(), 'client': 'native'})
    token = result.get('accessToken') if isinstance(result, dict) else None
    if not token:
        raise HTTPException(503, 'No se pudo iniciar sesión')
    me = upstream(cfg, 'GET', '/auth/me', headers={'Authorization': 'Bearer ' + token})
    return {'accessToken': token, 'organizations': me.get('organizations', [])}

@app.post('/session/logout')
def logout(request: Request):
    cfg = ClinicalSettings.from_env()
    if cfg.auth_mode == 'superkanes':
        upstream(cfg, 'POST', '/auth/logout', headers=credentials(request))
    return {'ok': True}

@app.get('/')
def home():
    return FileResponse(Path(__file__).parent / 'static/index.html')

@app.get('/static/{name}')
def asset(name: str):
    if name not in {'app.js', 'style.css'}:
        raise HTTPException(404)
    return FileResponse(Path(__file__).parent / 'static' / name)

