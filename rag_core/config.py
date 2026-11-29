"""RAGConfig: the configuration a host application injects into RAGEngine.

rag_core never reads environment variables for these values, so it stays
embeddable in a multi-tenant host (constitution: Technology & Architecture
Constraints).
"""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_SECTIONS: dict[str, tuple[str, ...]] = {
    "models": ("active_model", "fallback_model", "embedding_model"),
    "chunking": ("chunk_size", "chunk_overlap"),
    "retrieval": ("top_k", "relevance_threshold"),
    "storage": ("persist_dir",),
}


@dataclass(frozen=True)
class RAGConfig:
    """Immutable engine settings. Model values are registry keys (see llm/registry.py)."""

    active_model: str = "ollama:gemma3:4b"
    fallback_model: str | None = "ollama:llama3.1:8b"
    embedding_model: str = "ollama:nomic-embed-text:v1.5"
    chunk_size: int = 800
    chunk_overlap: int = 120
    top_k: int = 4
    relevance_threshold: float = 0.4
    persist_dir: Path = Path("rag_core/data/chroma_db")

    def __post_init__(self) -> None:
        object.__setattr__(self, "persist_dir", Path(self.persist_dir))
        self._validate()

    def _validate(self) -> None:
        for name in ("active_model", "embedding_model"):
            if not getattr(self, name):
                raise ValueError(f"{name} must be a non-empty model key")
        if self.fallback_model is not None and not self.fallback_model:
            raise ValueError("fallback_model must be a model key or None")
        if self.chunk_size < 1:
            raise ValueError("chunk_size must be >= 1")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")
        if self.top_k < 1:
            raise ValueError("top_k must be >= 1")
        if not 0.0 <= self.relevance_threshold <= 1.0:
            raise ValueError("relevance_threshold must be between 0.0 and 1.0")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, base_dir: Path | None = None) -> RAGConfig:
        """Build a config from the sectioned layout used by config.example.toml.

        A relative persist_dir is resolved against base_dir when given, so the
        result does not depend on the process's working directory.
        """
        values: dict[str, Any] = {}
        for section, body in data.items():
            if section not in _SECTIONS:
                raise ValueError(f"Unknown config section: [{section}]")
            if not isinstance(body, Mapping):
                raise ValueError(f"Config section [{section}] must be a table")
            unknown = set(body) - set(_SECTIONS[section])
            if unknown:
                raise ValueError(f"Unknown key(s) in [{section}]: {', '.join(sorted(unknown))}")
            values.update(body)

        persist_dir = values.get("persist_dir")
        if persist_dir is not None and base_dir is not None:
            path = Path(persist_dir)
            values["persist_dir"] = path if path.is_absolute() else base_dir / path
        return cls(**values)

    @classmethod
    def from_file(cls, path: str | Path) -> RAGConfig:
        """Load a TOML file; a relative persist_dir is resolved against the file's folder."""
        file_path = Path(path)
        with file_path.open("rb") as handle:
            data = tomllib.load(handle)
        return cls.from_dict(data, base_dir=file_path.resolve().parent)
