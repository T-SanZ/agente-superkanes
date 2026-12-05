"""Índice independiente: nunca recibe ni guarda casos del veterinario."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from rag.chunker import chunk_text

CHUNK_SIZE = 1200
OVERLAP = 200


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_file(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Ruta de corpus fuera de su directorio")
    return path


def public_url(value: str) -> str:
    u = urlsplit(value)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("URL bibliográfica inválida")
    return value


def load_chunks(root: Path) -> tuple[list[dict], dict]:
    chunks, seen = [], set()
    for path in sorted((root / "records").glob("*.json")):
        r = json.loads(path.read_text(encoding="utf-8"))
        article_id = r["id"]
        if not re.fullmatch(r"PMC\d+", article_id) or article_id in seen:
            raise ValueError("Identificador bibliográfico inválido o duplicado")
        license_name = str(r.get("license", "")).lower().strip().replace('-', ' ')
        if license_name not in {"cc by", "cc0"}:
            continue
        original = r.get("original_file") or r.get("pdf_file")
        if not original or digest(safe_file(root, original)) != r.get("sha256"):
            raise ValueError(f"Integridad del original no válida: {article_id}")
        if digest(safe_file(root, r["text_file"])) != r.get("text_sha256"):
            raise ValueError(f"Integridad del texto no válida: {article_id}")
        species = [s for s in r.get("species", []) if s in {"dog", "cat"}]
        if not species:
            continue
        seen.add(article_id)
        sections = r.get("sections") or [
            {"title": f"Página {p['page']}", "text": p["text"], "page": p["page"]}
            for p in r.get("pages", []) if p.get("text")]
        if not sections:
            sections = [{"title": "Texto extraído", "text": r.get("text", "")}]
        for n, section in enumerate(sections):
            # La bibliografía referenciada no es evidencia de un caso descrito en el artículo.
            title = str(section.get("title") or section.get("id") or f"Sección {n + 1}")
            if re.search(r"references|bibliograf|acknowledg|conflict of interest|funding", title, re.I):
                continue
            for i, text in enumerate(chunk_text(str(section.get("text", "")), CHUNK_SIZE, OVERLAP)):
                if len(text.strip()) < 60:
                    continue
                chunks.append({"chunk_id": f"{article_id}-{n}-{i}", "article_id": article_id,
                               "title": r["title"], "section": title, "page": section.get("page"),
                               "doi": r.get("doi"), "url": public_url(r["source_url"]),
                               "license": license_name, "reviewed": r.get("manual_validation") is True,
                               "species": species, "text": text, "original_sha256": r["sha256"]})
    if not chunks:
        raise ValueError("No hay fragmentos bibliográficos elegibles")
    return chunks, {"articles": len(seen), "chunks": len(chunks),
                    "reviewed_articles": len({c['article_id'] for c in chunks if c['reviewed']})}


def open_index(root: Path):
    import chromadb
    from chromadb.config import Settings
    pointer = json.loads((root / "current.json").read_text())
    version = pointer["version"]
    if not re.fullmatch(r"[a-f0-9]{16}", version):
        raise ValueError("Versión de índice inválida")
    folder = root / version
    if digest(folder / "manifest.json") != pointer["manifest_sha256"]:
        raise ValueError("Manifest del índice alterado")
    manifest = json.loads((folder / "manifest.json").read_text())
    client = chromadb.PersistentClient(path=str(folder / "chroma"), settings=Settings(anonymized_telemetry=False))
    collection = client.get_collection("bibliografia", embedding_function=None)
    if collection.count() != len(manifest["chunks"]):
        raise ValueError("Índice incompleto")
    return manifest, collection
