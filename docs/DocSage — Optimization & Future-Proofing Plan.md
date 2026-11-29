# DocSage — Optimization & Future-Proofing Plan

*A backend optimization plan for DocSage, structured for future integration as a module into a larger application*

## 1. Purpose & Scope

This plan converts the current Streamlit prototype into a production-ready backend component. Two goals anchor every decision below:

1. **Modularity** — the RAG core must run as an importable module/service inside a larger application, not just a standalone Streamlit app.
2. **Future-proof model swapping** — new LLMs or embedding models should be addable via configuration, not code rewrites.

## 2. Current State — Issues Carried Forward

| # | Issue | Status |
| --- | --- | --- |
| 1 | Shared global vector collection leaks data across concurrent users | Open — fixed via session-scoped engine instances (Section 3.3) |
| 2 | No similarity-score floor before generation → hallucination risk | Open — addressed in P0 backlog |
| 3 | Chunk IDs reset per batch, breaking re-indexing | Open — addressed in P0 backlog |
| 4 | Excel sheets flattened to one blob, losing header/row structure | Open — addressed in P1 backlog |
| 5 | Vector store client re-instantiated on every Streamlit rerun | Open — addressed in P1 backlog |
| 6 | Implementation roadmap section was a placeholder | Resolved in this document |

## 3. Strategic Fix: Decouple Core Logic from the UI

### 3.1 Target Package Structure

```
rag_core/                      # importable module — no Streamlit dependency
├── __init__.py                # public API: RAGEngine class
├── ingestion/
│   ├── loaders.py
│   ├── chunker.py
│   └── pipeline.py
├── retrieval/
│   ├── embeddings.py
│   ├── vectorstore.py
│   └── rag_chain.py
├── llm/
│   ├── registry.py             # NEW — model registry & swap logic
│   └── client.py
├── config.py
└── data/

apps/
└── streamlit_app/
    └── app.py                  # thin UI layer, imports rag_core
```

### 3.2 Public API Contract

This is the surface the future "big project" will actually import:

```python
from rag_core import RAGEngine

engine = RAGEngine(session_id="user-123", config=RAGConfig(...))
engine.ingest(file_paths: list[str]) -> IngestResult
engine.query(question: str, top_k: int = 4) -> QueryResult   # answer + sources
engine.reset(session_id: str) -> None
```

Any consuming project — a FastAPI service, a Django app, an internal CLI — only ever touches `RAGEngine`. It never reaches into `vectorstore.py` or `llm/client.py` directly. This is what lets Chroma swap to pgvector, or Ollama swap to a hosted model, later without breaking callers.

### 3.3 Statelessness & Session Handling

- Replace the global `collection` singleton with `RAGEngine` instances keyed by `session_id` — this fixes Issue #1 permanently rather than patching it per deployment.
- No module-level mutable state anywhere inside `rag_core`, since the module must be safe to import into a multi-request host process.

## 4. Tactical Action: Prioritized Optimization Backlog

| Priority | Item | Why | Effort |
| --- | --- | --- | --- |
| P0 | Session-isolated collections | Data leakage across users | S |
| P0 | Similarity-score floor before generation | Hallucination control | S |
| P0 | Content-hash chunk IDs | Safe re-indexing | S |
| P1 | Row-group-aware Excel chunking | Table queries currently degrade | M |
| P1 | Cache vector store client at the UI layer | Latency | S |
| P1 | Batch embedding calls instead of per-chunk | Throughput on large uploads | S |
| P2 | Hybrid BM25 + vector retrieval | Recall on exact-term queries (invoice #, SKU) | M |
| P2 | Cross-encoder reranking of top-k results | Precision on ambiguous queries | M |
| P2 | Async ingestion queue for large files | UI/API responsiveness | M |
| P3 | Structured logging + eval harness (recall/hallucination metrics) | Regression detection on model swaps | M |

## 5. LLM Model Setup & Update Process

Goal: swapping or upgrading the LLM (or embedding model) should be a **config change plus a pull**, never a code change.

### 5.1 Model Registry Pattern

```python
# llm/registry.py
MODEL_REGISTRY = {
    "ollama:llama3.1:8b": {"provider": "ollama", "model": "llama3.1:8b"},
    "ollama:qwen2.5:7b":  {"provider": "ollama", "model": "qwen2.5:7b"},
    "hf:mistral-7b":      {"provider": "hf", "model": "mistralai/Mistral-7B-Instruct-v0.3"},
}

def get_client(model_key: str):
    cfg = MODEL_REGISTRY[model_key]
    return OllamaClient(cfg["model"]) if cfg["provider"] == "ollama" else HFClient(cfg["model"])
```

`config.py` then holds a single line — `ACTIVE_MODEL = "ollama:llama3.1:8b"` — and changing that one value swaps the model app-wide.

### 5.2 Process to Add or Update a Model

**Ollama:**

1. Pull the new model: `ollama pull <model-name>`
2. Add an entry to `MODEL_REGISTRY`
3. Run the evaluation set (Section 4, P3) against the new model to check for regression before flipping `ACTIVE_MODEL`
4. Update `ACTIVE_MODEL` in `config.py`, or an environment variable for containerized deployments
5. Keep the previous model's registry entry for one release cycle — this enables instant rollback by reverting a single config line

**Hugging Face:**

1. Confirm the model supports chat completion via `huggingface_hub.InferenceClient`
2. Add the model ID and required `HF_TOKEN` to secrets/environment
3. Add a registry entry and run the same evaluation pass
4. Update `ACTIVE_MODEL`

### 5.3 Rollback & Safety

- Keep an `ACTIVE_MODEL` + `FALLBACK_MODEL` pair rather than deleting the prior entry immediately — a failed health check can then auto-revert.
- Pin exact model versions/tags (`llama3.1:8b`, not `llama3.1:latest`) so behavior doesn't silently drift on a routine `ollama pull`.
- Re-run the eval harness (Section 4, P3) on every model change — this is the guardrail that catches a quality regression before it reaches users.

## 6. Module Integration Guidelines

For the future "big project" that will depend on this backend:

- **Distribution:** package `rag_core` as an internal pip-installable package (`pip install -e .` for now; a private index or git dependency once the larger project consumes it).
- **Interface stability:** treat `RAGEngine`'s public methods as a versioned contract and semver the package (`0.x` while iterating, `1.0` once the parent project depends on it).
- **Config injection:** the parent project passes its own `RAGConfig` (model keys, chunk size, persist path) rather than `rag_core` reading global environment variables directly — this keeps it embeddable in a multi-tenant host app.
- **No UI assumptions:** `rag_core` must never import `streamlit`. This is the hard boundary that keeps it portable to a FastAPI or Django host later.

## 7. Rollout Phases

| Phase | Scope | Outcome |
| --- | --- | --- |
| 1 | Apply P0 fixes + extract the `rag_core` package skeleton | Current issues patched, module boundary exists |
| 2 | P1 items + model registry (Section 5) | Safe for internal pilot, model swaps are config-only |
| 3 | P2 items + eval harness | Retrieval quality hardened, regression-safe |
| 4 | Package versioning + integration contract finalized | Ready to be imported into the larger project |

> ⚠️ **Operational Risk:** If `rag_core` is extracted *after* the larger project starts depending on it, every interface change becomes a breaking change for a consumer team. Do the extraction (Phase 1) before any external team starts integrating, not after.
