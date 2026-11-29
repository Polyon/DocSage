"""Per-session state and the registry that owns it (constitution Principle IV).

There is deliberately no module-level registry: each host creates a
SessionRegistry (or lets RAGEngine create one), so importing rag_core into a
multi-request process never shares state implicitly.
"""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime


def collection_name_for(session_id: str) -> str:
    """Return a Chroma-safe collection name that is unique to `session_id`.

    Chroma limits names to 3-63 characters of [A-Za-z0-9._-], while session ids
    are arbitrary caller strings, so the id is hashed rather than embedded.
    """
    _require_session_id(session_id)
    return "docsage_" + hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:32]


def _require_session_id(session_id: str) -> None:
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id must be a non-empty string")


class SessionState:
    """Mutable state for one session. Safe to share across threads."""

    def __init__(self, session_id: str) -> None:
        _require_session_id(session_id)
        self.session_id = session_id
        self.created_at = datetime.now(UTC)
        self._lock = threading.Lock()
        self._indexing_count = 0
        self._document_ids: set[str] = set()

    @property
    def collection_name(self) -> str:
        return collection_name_for(self.session_id)

    @property
    def indexing_in_progress(self) -> bool:
        with self._lock:
            return self._indexing_count > 0

    @contextmanager
    def indexing(self) -> Iterator[None]:
        """Mark the session as indexing. A counter keeps overlapping ingests from
        clearing each other's flag; the flag is always cleared, even on error."""
        with self._lock:
            self._indexing_count += 1
        try:
            yield
        finally:
            with self._lock:
                self._indexing_count -= 1

    @property
    def document_ids(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._document_ids)

    def add_document(self, document_id: str) -> None:
        with self._lock:
            self._document_ids.add(document_id)

    def clear(self) -> None:
        """Forget all documents. Does not touch the indexing counter, which belongs
        to ingests that are still running."""
        with self._lock:
            self._document_ids.clear()


class SessionRegistry:
    """Creates, finds, and removes SessionState objects keyed by session_id."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: dict[str, SessionState] = {}

    def get_or_create(self, session_id: str) -> SessionState:
        _require_session_id(session_id)
        with self._lock:
            state = self._sessions.get(session_id)
            if state is None:
                state = self._sessions[session_id] = SessionState(session_id)
            return state

    def get(self, session_id: str) -> SessionState | None:
        with self._lock:
            return self._sessions.get(session_id)

    def remove(self, session_id: str) -> None:
        """Drop one session only; other sessions are untouched (FR-012)."""
        with self._lock:
            self._sessions.pop(session_id, None)

    def session_ids(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._sessions)
