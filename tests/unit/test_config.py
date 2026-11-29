from pathlib import Path

import pytest

from rag_core.config import RAGConfig


def test_example_config_loads_and_resolves_persist_dir_against_its_folder():
    path = Path(__file__).resolve().parents[2] / "config.example.toml"
    config = RAGConfig.from_file(path)

    assert config.active_model == "ollama:gemma3:4b"
    assert config.embedding_model == "ollama:nomic-embed-text:v1.5"
    assert config.persist_dir == path.parent / "rag_core" / "data" / "chroma_db"


def test_from_dict_uses_defaults_for_missing_values():
    config = RAGConfig.from_dict({"retrieval": {"top_k": 7}})

    assert config.top_k == 7
    assert config.chunk_size == RAGConfig().chunk_size


def test_from_dict_rejects_unknown_section_and_key():
    with pytest.raises(ValueError, match="Unknown config section"):
        RAGConfig.from_dict({"modles": {}})
    with pytest.raises(ValueError, match="Unknown key"):
        RAGConfig.from_dict({"models": {"actve_model": "ollama:gemma3:4b"}})


@pytest.mark.parametrize(
    "overrides",
    [
        {"chunk_size": 0},
        {"chunk_size": 100, "chunk_overlap": 100},
        {"chunk_overlap": -1},
        {"top_k": 0},
        {"relevance_threshold": 1.5},
        {"active_model": ""},
    ],
)
def test_invalid_values_are_rejected(overrides):
    with pytest.raises(ValueError):
        RAGConfig(**overrides)


def test_config_does_not_read_environment(monkeypatch):
    monkeypatch.setenv("ACTIVE_MODEL", "ollama:something-else:1b")
    assert RAGConfig().active_model == "ollama:gemma3:4b"
