"""Contract tests for the public RAGEngine API (contracts/rag_engine_contract.md)."""

import pytest

from rag_core import RAGConfig, RAGEngine, SessionRegistry
from rag_core.llm.registry import ModelKindMismatchError, UnknownModelError
from rag_core.models import Chunk, Location


def _chunk(session: str) -> Chunk:
    return Chunk(
        chunk_id=f"{session}-c1",
        document_id=f"{session}-d1",
        session_id=session,
        file_name="secret.pdf",
        text=f"private to {session}",
        location=Location(page=1),
    )


def test_construction_isolates_sessions(config):
    """No state from one session_id is reachable through another instance."""
    alice = RAGEngine("alice", config)
    bob = RAGEngine("bob", config)

    alice._store.add([_chunk("alice")], [[1.0, 0.0]])

    assert alice._store.count() == 1
    assert bob._store.count() == 0
    assert bob._store.search([1.0, 0.0], top_k=4) == []
    assert alice._store.collection_name != bob._store.collection_name


def test_isolation_holds_when_a_new_engine_is_built_for_another_session(config):
    RAGEngine("alice", config)._store.add([_chunk("alice")], [[1.0, 0.0]])

    assert RAGEngine("bob", config)._store.search([1.0, 0.0], top_k=4) == []
    assert RAGEngine("alice", config)._store.count() == 1


def test_engines_without_a_shared_registry_keep_separate_session_state(config):
    first = RAGEngine("alice", config)
    second = RAGEngine("alice", config)

    assert first._session is not second._session


def test_engines_given_the_same_registry_share_session_state(config):
    registry = SessionRegistry()

    first = RAGEngine("alice", config, registry=registry)
    second = RAGEngine("alice", config, registry=registry)

    assert first._session is second._session


@pytest.mark.parametrize("bad", ["", "  "])
def test_session_id_must_be_non_empty(config, bad):
    with pytest.raises(ValueError):
        RAGEngine(bad, config)


def test_unknown_or_mistyped_models_fail_at_construction(tmp_path):
    with pytest.raises(UnknownModelError):
        RAGEngine("s", RAGConfig(active_model="ollama:missing:1b", persist_dir=tmp_path))
    with pytest.raises(ModelKindMismatchError):
        RAGEngine("s", RAGConfig(embedding_model="ollama:gemma3:4b", persist_dir=tmp_path))


def test_public_methods_match_the_contract_signatures(config):
    engine = RAGEngine("s", config)

    assert engine.session_id == "s"
    assert engine.config is config
    for name in ("ingest", "query", "reset"):
        assert callable(getattr(engine, name))


def test_rag_core_sources_do_not_import_a_ui_framework():
    import ast
    from pathlib import Path

    import rag_core

    package_dir = Path(rag_core.__file__).parent
    for source in package_dir.rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            assert not any(n.split(".")[0] == "streamlit" for n in names), source
