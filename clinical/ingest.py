"""python -m clinical.ingest: indexa únicamente bibliografía pública existente."""
from __future__ import annotations

import hashlib
import json
import os
import uuid

from agent.config import Settings
from agent.llm import make_client
from clinical.config import ClinicalSettings
from clinical.corpus import CHUNK_SIZE, OVERLAP, digest, load_chunks, open_index


def build(settings: ClinicalSettings, client, deployment: str) -> dict:
    import fcntl
    settings.index_dir.mkdir(parents=True, exist_ok=True)
    with (settings.index_dir / '.index.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Ya hay una indexación en curso') from exc
        return _build(settings, client, deployment)


def _build(settings: ClinicalSettings, client, deployment: str) -> dict:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    chunks, counts = load_chunks(settings.dataset_dir)
    fingerprint = json.dumps({"chunks": chunks, "embedding_deployment": deployment,
                              "size": CHUNK_SIZE, "overlap": OVERLAP, "format": 1}, sort_keys=True)
    version = hashlib.sha256(fingerprint.encode()).hexdigest()[:16]
    root = settings.index_dir
    root.mkdir(parents=True, exist_ok=True)
    folder = root / version
    # Reejecuciones nunca pisan una versión incompleta ni un índice servido.
    if (folder / "manifest.json").exists():
        manifest = json.loads((folder / "manifest.json").read_text())
        if (manifest.get('version') != version or manifest.get('embedding_deployment') != deployment
                or manifest.get('chunks') != {c['chunk_id']: c for c in chunks}):
            raise ValueError('Manifest incompatible; no se activó la versión')
        counts = manifest["counts"]
    else:
        folder.mkdir(exist_ok=True)
        db = chromadb.PersistentClient(path=str(folder / "chroma"), settings=ChromaSettings(anonymized_telemetry=False))
        col = db.get_or_create_collection("bibliografia", metadata={"hnsw:space": "cosine"}, embedding_function=None)
        # Una versión no publicada se puede reanudar sin duplicar embeddings confirmados.
        existing = set(col.get(include=[])['ids'])
        if not existing.issubset({c['chunk_id'] for c in chunks}):
            raise ValueError("Versión parcial incompatible")
        dimensions, tokens = None, 0
        if existing:
            dimensions = len(col.get(ids=[next(iter(existing))], include=['embeddings'])['embeddings'][0])
        for start in range(0, len(chunks), 32):
            batch = [c for c in chunks[start:start + 32] if c['chunk_id'] not in existing]
            if not batch:
                continue
            response = client.embeddings.create(model=deployment,
                input=[f"{c['title']}\n{c['section']}\n{c['text']}" for c in batch])
            vectors = [d.embedding for d in sorted(response.data, key=lambda d: d.index)]
            if len(vectors) != len(batch) or not vectors:
                raise ValueError("Embeddings incompletos")
            dimensions = dimensions or len(vectors[0])
            if any(len(v) != dimensions for v in vectors):
                raise ValueError("Dimensiones incompatibles")
            tokens += getattr(response.usage, "total_tokens", 0)
            col.add(ids=[c['chunk_id'] for c in batch], embeddings=vectors,
                    metadatas=[{"dog": 'dog' in c['species'], "cat": 'cat' in c['species']} for c in batch])
        manifest = {"format": 1, "version": version, "embedding_deployment": deployment,
                    "dimensions": dimensions, "counts": counts, "embedding_tokens": tokens,
                    "chunk_size": CHUNK_SIZE, "overlap": OVERLAP,
                    "chunks": {c['chunk_id']: c for c in chunks}}
        pending = folder / 'manifest.pending.json'
        pending.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        os.replace(pending, folder / 'manifest.json')
    db = chromadb.PersistentClient(path=str(folder / 'chroma'), settings=ChromaSettings(anonymized_telemetry=False))
    col = db.get_collection('bibliografia', embedding_function=None)
    if col.count() != len(chunks) or set(col.get(include=[])['ids']) != {c['chunk_id'] for c in chunks}:
        raise ValueError('Índice incompleto; se conserva la versión activa')
    pointer = {"version": version, "manifest_sha256": digest(folder / "manifest.json")}
    temp = root / f".pointer-{uuid.uuid4().hex}.tmp"
    temp.write_text(json.dumps(pointer))
    os.replace(temp, root / "current.json")
    open_index(root)
    return {"version": version, **counts, "embedding_tokens": manifest.get("embedding_tokens", 0)}


def main():
    s = Settings.from_env()
    result = build(ClinicalSettings.from_env(), make_client(s), s.embeddings_deployment)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
