"""Model registry: models are selected by key from configuration, never in code
(constitution Principle V).

Ollama entries must carry an explicit tag other than "latest", so a routine
`ollama pull` cannot silently change behaviour.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from rag_core.config import RAGConfig
from rag_core.models import ModelKind, ModelProvider, ModelSpec


class UnknownModelError(KeyError):
    """The configured model key is not in the registry."""


class ModelKindMismatchError(ValueError):
    """A key was used in a slot for a different kind of model (e.g. an LLM as embedder)."""


class UnpinnedModelError(ValueError):
    """A registry entry does not pin an exact version."""


def parse_model_key(key: str, kind: ModelKind, revision: str | None = None) -> ModelSpec:
    """Build a pinned ModelSpec from a "provider:model" key such as "ollama:gemma3:4b"."""
    provider_name, sep, model = key.partition(":")
    if not sep or not model:
        raise ValueError(f"Model key must look like 'provider:model', got {key!r}")
    try:
        provider = ModelProvider(provider_name)
    except ValueError:
        raise ValueError(f"Unknown model provider {provider_name!r} in key {key!r}") from None
    spec = ModelSpec(key=key, provider=provider, model=model, kind=kind, revision=revision)
    validate_pinned(spec)
    return spec


def validate_pinned(spec: ModelSpec) -> None:
    if spec.provider is ModelProvider.OLLAMA:
        name, sep, tag = spec.model.partition(":")
        if not name or not sep or not tag or tag == "latest":
            raise UnpinnedModelError(
                f"{spec.key}: Ollama models must pin an explicit tag other than 'latest'"
            )
    elif not spec.model:
        raise UnpinnedModelError(f"{spec.key}: a model id is required")


def _build_registry(*specs: ModelSpec) -> Mapping[str, ModelSpec]:
    registry: dict[str, ModelSpec] = {}
    for spec in specs:
        if spec.key in registry:
            raise ValueError(f"Duplicate registry key: {spec.key}")
        registry[spec.key] = spec
    return MappingProxyType(registry)


# Seeded from research.md section 8. Read-only: add entries here, not at runtime.
# The Hugging Face entry has no pinned revision yet; pin one (a commit hash) when
# the hosted fallback is first enabled.
MODEL_REGISTRY: Mapping[str, ModelSpec] = _build_registry(
    parse_model_key("ollama:gemma3:4b", ModelKind.LLM),
    parse_model_key("ollama:gpt-oss:20b", ModelKind.LLM),
    parse_model_key("ollama:llama3.1:8b", ModelKind.LLM),
    parse_model_key("hf:meta-llama/Meta-Llama-3-8B-Instruct", ModelKind.LLM),
    parse_model_key("ollama:nomic-embed-text:v1.5", ModelKind.EMBEDDING),
    parse_model_key("ollama:bge-m3:567m", ModelKind.EMBEDDING),
)


def get_model_spec(
    key: str,
    kind: ModelKind | None = None,
    registry: Mapping[str, ModelSpec] = MODEL_REGISTRY,
) -> ModelSpec:
    """Look up a registered model, optionally checking it is the expected kind."""
    try:
        spec = registry[key]
    except KeyError:
        known = ", ".join(sorted(registry))
        raise UnknownModelError(f"Model {key!r} is not registered. Registered: {known}") from None
    if kind is not None and spec.kind is not kind:
        raise ModelKindMismatchError(f"{key} is a {spec.kind} model, expected a {kind} model")
    return spec


@dataclass(frozen=True)
class ModelSelection:
    """The models in force for an engine: active LLM, optional fallback, embedder."""

    active: ModelSpec
    fallback: ModelSpec | None
    embedding: ModelSpec


def resolve_models(
    config: RAGConfig, registry: Mapping[str, ModelSpec] = MODEL_REGISTRY
) -> ModelSelection:
    """Resolve the config's model keys, failing fast on unknown or mis-typed models."""
    fallback = (
        get_model_spec(config.fallback_model, ModelKind.LLM, registry)
        if config.fallback_model
        else None
    )
    return ModelSelection(
        active=get_model_spec(config.active_model, ModelKind.LLM, registry),
        fallback=fallback,
        embedding=get_model_spec(config.embedding_model, ModelKind.EMBEDDING, registry),
    )
