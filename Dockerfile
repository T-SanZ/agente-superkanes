# Imagen del agente · S3 primer deploy · S8 endurecida: dos etapas y sin root.

# ---- Etapa 1 · build: instala las dependencias en un venv ----
FROM python:3.11-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt .
RUN pip install -r requirements.txt

# ---- Etapa 2 · final: solo el venv y el código, corriendo como 'app' ----
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 PATH=/opt/venv/bin:$PATH
RUN useradd --create-home --uid 10001 app
WORKDIR /srv
COPY --from=build /opt/venv /opt/venv
COPY agent ./agent
COPY app ./app
COPY obs ./obs
COPY rag ./rag
COPY tools ./tools
# El índice se construye ANTES del build y viaja dentro de la imagen:
#   VECTOR_STORE=json   → data/index.json   (python -m rag.ingest)
#   VECTOR_STORE=chroma → data/chroma/      (python -m rag.ingest --store chroma)
# 'app' es dueño de data/: Chroma y la memoria SQLite escriben ahí.
COPY --chown=app:app data ./data
USER app

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
