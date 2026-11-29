"""Chroma-backed vector store, one isolated collection per session.

Embeddings are supplied by the caller. The collection is created without an
embedding function, so Chroma never loads or downloads an embedding model of
its own and the embedding model stays configuration-driven (Principle V).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings

from rag_core.models import Chunk, Location, ScoredChunk
from rag_core.sessions import collection_name_for


class ChromaVectorStore:
    def __init__(self, persist_dir: str | Path, session_id: str) -> None:
        self._session_id = session_id
        self._collection_name = collection_name_for(session_id)
        Path(persist_dir).mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(persist_dir), settings=Settings(anonymized_telemetry=False)
        )
        self._collection = self._open_collection()

    @property
    def collection_name(self) -> str:
        return self._collection_name

    def _open_collection(self) -> Any:
        return self._client.get_or_create_collection(
            name=self._collection_name,
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
        )

    def add(self, chunks: Sequence[Chunk], embeddings: Sequence[Sequence[float]]) -> None:
        """Insert chunks, replacing any with the same id so re-indexing is idempotent (FR-004)."""
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")
        if not chunks:
            return
        foreign = {c.session_id for c in chunks} - {self._session_id}
        if foreign:
            raise ValueError("Refusing to store chunks that belong to another session")
        self._collection.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=[list(e) for e in embeddings],
            documents=[c.text for c in chunks],
            metadatas=[_to_metadata(c) for c in chunks],
        )

    def search(self, query_embedding: Sequence[float], top_k: int) -> list[ScoredChunk]:
        """Return up to top_k chunks, best first, each with a 0..1 relevance score."""
        if top_k < 1:
            raise ValueError("top_k must be >= 1")
        available = self._collection.count()
        if available == 0:
            return []
        result = self._collection.query(
            query_embeddings=[list(query_embedding)],
            n_results=min(top_k, available),
            where={"session_id": self._session_id},
            include=["documents", "metadatas", "distances"],
        )
        hits = zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0], strict=True
        )
        # Cosine distance is 0 (identical) to 2 (opposite); expose it as similarity.
        return [
            ScoredChunk(
                chunk=_from_metadata(chunk_id, text, meta),
                relevance_score=max(0.0, min(1.0, 1.0 - distance)),
            )
            for chunk_id, (text, meta, distance) in zip(result["ids"][0], hits, strict=True)
        ]

    def count(self) -> int:
        return self._collection.count()

    def reset(self) -> None:
        """Delete this session's collection and leave an empty one in its place."""
        self._client.delete_collection(self._collection_name)
        self._collection = self._open_collection()


def _to_metadata(chunk: Chunk) -> dict[str, str | int]:
    # Chroma metadata accepts only scalars and rejects None, so unset fields are omitted.
    metadata: dict[str, str | int] = {
        "session_id": chunk.session_id,
        "document_id": chunk.document_id,
        "file_name": chunk.file_name,
    }
    if chunk.location.page is not None:
        metadata["page"] = chunk.location.page
    if chunk.location.sheet is not None:
        metadata["sheet"] = chunk.location.sheet
    if chunk.location.section is not None:
        metadata["section"] = chunk.location.section
    return metadata


def _from_metadata(chunk_id: str, text: str, meta: dict[str, Any]) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        document_id=meta["document_id"],
        session_id=meta["session_id"],
        file_name=meta["file_name"],
        text=text,
        location=Location(
            page=meta.get("page"), sheet=meta.get("sheet"), section=meta.get("section")
        ),
    )
