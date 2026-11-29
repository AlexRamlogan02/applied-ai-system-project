from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np

from .documents import Document
from .system import Citation


@dataclass(frozen=True)
class Chunk:
    id: int
    text: str
    citation: Citation


def chunk_documents(documents: Sequence[Document], size: int = 800, overlap: int = 100) -> Tuple[Chunk, ...]:
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk size must be positive and overlap smaller than size.")
    chunks: List[Chunk] = []
    for document in documents:
        for page in document.pages:
            text = page.text.strip()
            start = 0
            while start < len(text):
                end = min(start + size, len(text))
                if end < len(text):
                    boundary = text.rfind(" ", start + size // 2, end)
                    if boundary > start:
                        end = boundary
                chunk_text = text[start:end].strip()
                if chunk_text:
                    chunks.append(Chunk(len(chunks), chunk_text, Citation(document.name, page.number)))
                if end == len(text):
                    break
                start = max(start + 1, end - overlap)
    return tuple(chunks)


class NotesIndex:
    """Session-local semantic index using a local sentence-transformer model."""

    def __init__(self, chunks: Sequence[Chunk], model: Optional[Any] = None) -> None:
        if not chunks:
            raise ValueError("At least one text chunk is required.")
        if model is None:
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        self.chunks = tuple(chunks)
        self._model = model
        vectors = np.asarray(model.encode([chunk.text for chunk in chunks]), dtype=float)
        if vectors.ndim != 2 or vectors.shape[0] != len(chunks) or vectors.shape[1] == 0:
            raise ValueError("The embedding model returned invalid vectors.")
        norms = np.linalg.norm(vectors, axis=1)
        if not np.all(np.isfinite(vectors)) or np.any(norms == 0):
            raise ValueError("The embedding model returned invalid vectors.")
        self._vectors = vectors / norms[:, None]

    def search(self, query: str, limit: int = 3) -> Tuple[Chunk, ...]:
        if not query.strip() or limit < 1:
            raise ValueError("A non-empty query and positive limit are required.")
        vector = np.asarray(self._model.encode([query]), dtype=float)
        if vector.shape != (1, self._vectors.shape[1]) or not np.all(np.isfinite(vector)):
            raise ValueError("The embedding model returned an invalid query vector.")
        norm = np.linalg.norm(vector[0])
        if norm == 0:
            raise ValueError("The embedding model returned a zero query vector.")
        scores = self._vectors @ (vector[0] / norm)
        indices = np.argsort(-scores, kind="stable")[:limit]
        return tuple(self.chunks[int(index)] for index in indices)