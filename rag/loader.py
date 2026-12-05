"""Carga de documentos (ya viene resuelto). Lee PDF con texto, .txt y .md.

Cada página de un PDF es un `Document` aparte: así la cita puede decir «archivo, p. 3».
Los PDF escaneados (imagen) no tienen texto: se avisan y se saltan.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SUPPORTED = {".pdf", ".txt", ".md"}


@dataclass(frozen=True)
class Document:
    source: str        # nombre del archivo
    page: int | None   # página (PDF) o None
    text: str


def load_documents(folder: str | Path) -> list[Document]:
    folder = Path(folder)
    if not folder.is_dir():
        raise FileNotFoundError(f"No existe la carpeta {folder}. Pon tus documentos en data/equipo/")
    docs: list[Document] = []
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() not in SUPPORTED or path.name.startswith("."):
            continue
        if path.suffix.lower() == ".pdf":
            docs.extend(_load_pdf(path))
        else:
            text = path.read_text(encoding="utf-8", errors="ignore").strip()
            if text:
                docs.append(Document(path.name, None, text))
    return docs


def _load_pdf(path: Path) -> list[Document]:
    from pypdf import PdfReader

    out = []
    for i, page in enumerate(PdfReader(str(path)).pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            out.append(Document(path.name, i, text))
    if not out:
        print(f"[AVISO] {path.name}: no tiene texto (¿escaneado?). Se salta.")
    return out
