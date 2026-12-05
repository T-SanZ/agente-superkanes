"""Chunking: partir el texto en pedazos que quepan en el contexto y se puedan citar."""
from __future__ import annotations

from dataclasses import dataclass

from rag.loader import Document


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str
    page: int | None
    text: str

    @property
    def citation(self) -> str:
        return f"{self.source}, p. {self.page}" if self.page else self.source


# ---------- BASE 1 ----------
def chunk_text(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    """Parte `text` en ventanas de `size` caracteres que se solapan `overlap` caracteres.

    - Cada chunk empieza `size - overlap` caracteres después del anterior.
    - El último chunk puede ser más corto. Un texto vacío devuelve [].
    - Si overlap >= size, es un error de configuración: lanza ValueError.
    """
    if overlap >= size:
        raise ValueError("overlap debe ser menor que size")
    text = text.strip()
    if not text:
        return []
    step = size - overlap
    chunks = []
    for start in range(0, len(text), step):
        chunks.append(text[start:start + size])
        if start + size >= len(text):
            break
    return chunks


def chunk_documents(docs: list[Document], size: int = 800, overlap: int = 100) -> list[Chunk]:
    out: list[Chunk] = []
    for d in docs:
        for i, piece in enumerate(chunk_text(d.text, size, overlap)):
            out.append(Chunk(id=f"{d.source}#{d.page or 0}-{i}", source=d.source, page=d.page, text=piece))
    return out
