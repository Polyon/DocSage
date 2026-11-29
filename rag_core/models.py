"""Core entities from data-model.md.

Plain dataclasses with no I/O, so every other module can depend on them.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime


def _now() -> datetime:
    return datetime.now(UTC)


class DocumentFormat(enum.StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"
    TXT = "txt"


class DocumentStatus(enum.StrEnum):
    PENDING = "pending"
    INDEXED = "indexed"
    INDEXED_NO_CONTENT = "indexed_no_content"
    REJECTED = "rejected"
    FAILED = "failed"


# pending is the only non-terminal state (data-model.md "State transitions").
_ALLOWED_TRANSITIONS: dict[DocumentStatus, frozenset[DocumentStatus]] = {
    DocumentStatus.PENDING: frozenset(
        {
            DocumentStatus.INDEXED,
            DocumentStatus.INDEXED_NO_CONTENT,
            DocumentStatus.REJECTED,
            DocumentStatus.FAILED,
        }
    ),
    DocumentStatus.INDEXED: frozenset(),
    DocumentStatus.INDEXED_NO_CONTENT: frozenset(),
    DocumentStatus.REJECTED: frozenset(),
    DocumentStatus.FAILED: frozenset(),
}

# Outcomes that must explain themselves to the caller (FR-016, FR-017, FR-019).
_REASON_REQUIRED = frozenset(
    {DocumentStatus.INDEXED_NO_CONTENT, DocumentStatus.REJECTED, DocumentStatus.FAILED}
)


class InvalidTransitionError(ValueError):
    """Raised when a Document is moved to a status its current status does not allow."""


@dataclass(frozen=True)
class Location:
    """Where a chunk came from. At least one field is set for any indexed chunk (FR-002)."""

    page: int | None = None
    sheet: str | None = None
    section: str | None = None

    def is_empty(self) -> bool:
        return self.page is None and self.sheet is None and self.section is None


@dataclass(frozen=True)
class Document:
    document_id: str
    session_id: str
    file_name: str
    format: DocumentFormat | None
    status: DocumentStatus = DocumentStatus.PENDING
    status_reason: str | None = None
    chunk_count: int = 0
    uploaded_at: datetime = field(default_factory=_now)

    def transition(
        self,
        status: DocumentStatus,
        reason: str | None = None,
        chunk_count: int | None = None,
    ) -> Document:
        """Return a copy moved to `status`, enforcing the allowed state machine."""
        if status not in _ALLOWED_TRANSITIONS[self.status]:
            raise InvalidTransitionError(f"Cannot move a document from {self.status} to {status}")
        if status in _REASON_REQUIRED and not reason:
            raise ValueError(f"A reason is required when moving a document to {status}")
        if status is DocumentStatus.INDEXED_NO_CONTENT:
            chunk_count = 0
        if status is DocumentStatus.INDEXED and (chunk_count is None or chunk_count < 1):
            raise ValueError("An indexed document must have at least one chunk")
        return replace(
            self,
            status=status,
            status_reason=reason,
            chunk_count=self.chunk_count if chunk_count is None else chunk_count,
        )


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    session_id: str
    file_name: str
    text: str
    location: Location
    # Embeddings are produced by the embedding adapter, not stored on the entity.


@dataclass(frozen=True)
class ScoredChunk:
    """A retrieved chunk with its relevance score (higher is more similar, 0..1)."""

    chunk: Chunk
    relevance_score: float


@dataclass(frozen=True)
class Citation:
    document_id: str
    file_name: str
    location: Location


class QueryStatus(enum.StrEnum):
    ANSWERED = "answered"
    INDEXING_IN_PROGRESS = "indexing_in_progress"
    NO_DOCUMENTS_INDEXED = "no_documents_indexed"
    NO_MATCH_FOUND = "no_match_found"
    MODEL_ERROR = "model_error"


@dataclass(frozen=True)
class QueryResult:
    status: QueryStatus
    answer_text: str
    citations: tuple[Citation, ...] = ()
    model_used: str | None = None

    def __post_init__(self) -> None:
        if self.citations and self.status is not QueryStatus.ANSWERED:
            raise ValueError("Only an answered query may carry citations")


@dataclass(frozen=True)
class QueryRecord:
    """The full Query & Answer exchange kept for diagnostics (FR-015)."""

    query_id: str
    session_id: str
    question: str
    candidate_chunks: tuple[ScoredChunk, ...]
    qualifying_chunks: tuple[ScoredChunk, ...]
    result: QueryResult
    created_at: datetime = field(default_factory=_now)


@dataclass(frozen=True)
class DocumentResult:
    document_id: str
    file_name: str
    status: DocumentStatus
    status_reason: str | None
    chunk_count: int

    def __post_init__(self) -> None:
        if self.status is DocumentStatus.PENDING:
            raise ValueError("An ingest result cannot report a pending document")
        if self.status in _REASON_REQUIRED and not self.status_reason:
            raise ValueError(f"status_reason is required when status is {self.status}")


@dataclass(frozen=True)
class IngestResult:
    results: tuple[DocumentResult, ...]


class ModelKind(enum.StrEnum):
    LLM = "llm"
    EMBEDDING = "embedding"


class ModelProvider(enum.StrEnum):
    OLLAMA = "ollama"
    HF = "hf"


class ModelRole(enum.StrEnum):
    ACTIVE = "active"
    FALLBACK = "fallback"


@dataclass(frozen=True)
class ModelSpec:
    """A registered model (the Model Configuration entity, minus the role)."""

    key: str
    provider: ModelProvider
    model: str
    kind: ModelKind
    # Hugging Face repo revision (commit hash) when one is pinned; unused for Ollama,
    # whose pin is the explicit tag inside `model`.
    revision: str | None = None
