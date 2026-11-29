import pytest

from rag_core.config import RAGConfig


@pytest.fixture
def config(tmp_path) -> RAGConfig:
    """A config whose persisted vector store lives in a throwaway directory."""
    return RAGConfig(persist_dir=tmp_path / "chroma")
