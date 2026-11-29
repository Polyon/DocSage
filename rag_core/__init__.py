"""DocSage core: a UI-independent RAG engine.

Host applications depend only on what is exported here (constitution
Principle I). Changing these signatures or their observable behaviour is a
breaking change and needs a MAJOR version bump (Principle VI).
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

from rag_core.config import RAGConfig
from rag_core.llm.registry import ModelSelection, resolve_models
from rag_core.logging_config import LOGGER_NAME, get_logger, log_event
from rag_core.models import (
    Citation,
    DocumentResult,
    DocumentStatus,
    IngestResult,
    Location,
    QueryResult,
    QueryStatus,
)
from rag_core.retrieval.vectorstore import ChromaVectorStore
from rag_core.sessions import SessionRegistry, SessionState

__version__ = "0.1.0"

# Library convention: stay silent unless the host configures logging.
logging.getLogger(LOGGER_NAME).addHandler(logging.NullHandler())

__all__ = [
    "Citation",
    "DocumentResult",
    "DocumentStatus",
    "IngestResult",
    "Location",
    "QueryResult",
    "QueryStatus",
    "RAGConfig",
    "RAGEngine",
    "SessionRegistry",
    "__version__",
]

_logger = get_logger("engine")


class RAGEngine:
    """Answers questions about one session's documents.

    All state is per instance and per session_id, so engines for different
    sessions never see each other's data (Principle IV). Pass a shared
    `registry` when a host builds several engines for the same session and they
    must agree on, for example, whether indexing is in progress.
    """

    def __init__(
        self,
        session_id: str,
        config: RAGConfig,
        *,
        registry: SessionRegistry | None = None,
    ) -> None:
        self._config = config
        self._registry = registry if registry is not None else SessionRegistry()
        self._session: SessionState = self._registry.get_or_create(session_id)
        self._models: ModelSelection = resolve_models(config)
        self._store = ChromaVectorStore(config.persist_dir, session_id)
        log_event(
            _logger,
            "engine_created",
            session_id=session_id,
            active_model=self._models.active.key,
            embedding_model=self._models.embedding.key,
        )

    @property
    def session_id(self) -> str:
        return self._session.session_id

    @property
    def config(self) -> RAGConfig:
        return self._config

    def ingest(self, file_paths: Sequence[str]) -> IngestResult:
        raise NotImplementedError("ingest() is implemented in task T017")

    def query(self, question: str, top_k: int = 4) -> QueryResult:
        raise NotImplementedError("query() is implemented in task T025")

    def reset(self) -> None:
        raise NotImplementedError("reset() is implemented in task T028")
