import pytest

from rag_core.config import RAGConfig
from rag_core.llm.registry import (
    MODEL_REGISTRY,
    ModelKindMismatchError,
    UnknownModelError,
    UnpinnedModelError,
    get_model_spec,
    parse_model_key,
    resolve_models,
)
from rag_core.models import ModelKind, ModelProvider


def test_every_registered_ollama_model_is_pinned():
    for spec in MODEL_REGISTRY.values():
        if spec.provider is ModelProvider.OLLAMA:
            assert ":" in spec.model
            assert not spec.model.endswith(":latest")


def test_registry_is_seeded_with_the_researched_models():
    assert {
        "ollama:gemma3:4b",
        "ollama:gpt-oss:20b",
        "ollama:llama3.1:8b",
        "hf:meta-llama/Meta-Llama-3-8B-Instruct",
        "ollama:nomic-embed-text:v1.5",
        "ollama:bge-m3:567m",
    } <= set(MODEL_REGISTRY)


def test_registry_is_read_only():
    with pytest.raises(TypeError):
        MODEL_REGISTRY["ollama:x:1"] = None  # type: ignore[index]


@pytest.mark.parametrize("key", ["ollama:gemma3", "ollama:gemma3:latest", "ollama:gemma3:"])
def test_unpinned_ollama_keys_are_rejected(key):
    with pytest.raises(UnpinnedModelError):
        parse_model_key(key, ModelKind.LLM)


@pytest.mark.parametrize("key", ["gemma3:4b", "nope:gemma3:4b", "ollama:"])
def test_malformed_keys_are_rejected(key):
    with pytest.raises(ValueError):
        parse_model_key(key, ModelKind.LLM)


def test_get_model_spec_splits_provider_from_model_name():
    spec = get_model_spec("ollama:gemma3:4b")

    assert (spec.provider, spec.model, spec.kind) == (
        ModelProvider.OLLAMA,
        "gemma3:4b",
        ModelKind.LLM,
    )


def test_unknown_model_lists_what_is_registered():
    with pytest.raises(UnknownModelError, match="ollama:gemma3:4b"):
        get_model_spec("ollama:missing:1b")


def test_kind_is_checked():
    with pytest.raises(ModelKindMismatchError):
        get_model_spec("ollama:nomic-embed-text:v1.5", ModelKind.LLM)


def test_default_config_resolves_to_active_fallback_and_embedding():
    selection = resolve_models(RAGConfig())

    assert selection.active.key == "ollama:gemma3:4b"
    assert selection.fallback is not None
    assert selection.fallback.key == "ollama:llama3.1:8b"
    assert selection.embedding.key == "ollama:nomic-embed-text:v1.5"


def test_fallback_is_optional():
    assert resolve_models(RAGConfig(fallback_model=None)).fallback is None


def test_swapping_the_active_model_is_a_config_change_only():
    selection = resolve_models(RAGConfig(active_model="ollama:gpt-oss:20b"))

    assert selection.active.model == "gpt-oss:20b"


def test_an_llm_cannot_be_configured_as_the_embedder():
    with pytest.raises(ModelKindMismatchError):
        resolve_models(RAGConfig(embedding_model="ollama:gemma3:4b"))
