# Phase 0 Research: Core Backend — Modular RAG Engine

**Input**: [spec.md](./spec.md), [constitution.md](../../.specify/memory/constitution.md), [DocSage — Build Plan.md](../../docs/DocSage%20—%20Build%20Plan.md), [DocSage — Optimization & Future-Proofing Plan.md](../../docs/DocSage%20—%20Optimization%20&%20Future-Proofing%20Plan.md)

This document resolves every `NEEDS CLARIFICATION` item that would otherwise
block the Technical Context in [plan.md](./plan.md), plus the three topics the
user explicitly asked to be researched: virtual environment configuration,
overall architecture, and the best available local/hosted LLM.

## 1. Language, Runtime & Virtual Environment

- **Decision**: Python 3.11, managed with the standard library's `venv` module
  (`python -m venv .venv`) and a `pyproject.toml` (PEP 621) as the single
  source of truth for dependencies and packaging metadata, built with
  `pip`/`build`/`setuptools` (no Poetry/Conda).
- **Rationale**: Every dependency named in the Build Plan (`pypdf`/`pdfplumber`,
  `python-docx`, `openpyxl`, `langchain-text-splitters`, `chromadb`, `ollama`,
  `huggingface_hub`) has mature wheels for Python 3.11 across Windows/Linux/
  macOS. `venv` requires no extra tool install (it ships with CPython), which
  keeps onboarding to three commands and avoids a dependency-manager choice
  turning into its own maintenance burden — consistent with Principle VI
  (favor the option that's simplest to operate and diagnose). `pyproject.toml`
  is also required regardless of venv choice, since the constitution's
  Technology & Architecture Constraints section mandates that `rag_core` be
  distributable as an internally pip-installable package.
- **Alternatives considered**:
  - *Conda* — better for heavy native/CUDA dependencies, but none of this
    stack requires it; adds an extra installer and environment-activation
    model beyond what the project needs.
  - *Poetry* — nicer lockfile UX, but introduces a second packaging
    philosophy on top of `pyproject.toml` and a tool the contributor must
    install separately; deferred until the project outgrows plain pip.
  - *Docker-only workflow* — good for deployment parity, but unnecessarily
    heavy for local iteration on a Streamlit app talking to a local Ollama
    daemon; a `Dockerfile` can be added later without affecting `rag_core`'s
    own interface.
- **Windows-specific note**: activation is
  `.venv\Scripts\Activate.ps1` (PowerShell) rather than `source .venv/bin/activate`;
  this is documented in quickstart.md since the primary dev environment here is
  Windows.

## 2. Package Layout & Architecture

- **Decision**: Adopt the `rag_core/` + `apps/` split already designed in the
  Optimization & Future-Proofing Plan verbatim, as the Source Code structure
  for this feature (see plan.md's Project Structure section). `rag_core`
  exposes a single `RAGEngine` class (`ingest()`, `query()`, `reset()`) as its
  only public surface; `apps/streamlit_app` is a thin caller.
- **Rationale**: This structure is already a ratified constitutional
  requirement (Principle I: Modular, UI-Decoupled Core), not a new decision —
  Phase 1 only needs to make it concrete with real module boundaries. Reusing
  the structure already validated in the planning docs avoids re-litigating
  an architecture decision the project has already made deliberately.
- **Alternatives considered**: A single flat `app.py` + helper modules (the
  original Build Plan's MVP layout) was the v0 shape, but the Optimization
  Plan already identified it as blocking modular reuse (Issue carried
  forward #6 context) — superseded by the `rag_core`/`apps` split.

## 3. Session & Concurrency Model

- **Decision**: `RAGEngine` instances are created and cached per `session_id`
  by a lightweight in-process registry (a dict guarded by a lock) owned by
  the host application layer, not by `rag_core` itself holding module-level
  state. Each instance owns its own Chroma collection, named/namespaced by
  `session_id`.
- **Rationale**: Satisfies Principle IV (Statelessness & Session Isolation)
  with the simplest mechanism that fully solves the documented data-leak
  defect. An in-process registry is sufficient for the single-process
  "internal pilot" scale target in the Optimization Plan's Phase 2 outcome.
- **Alternatives considered**: An external session store (Redis) would allow
  multi-process/horizontal scaling, but nothing in the spec's Success
  Criteria or the project's stated pilot scope requires multi-process
  deployment yet; adding it now would be speculative complexity. This is
  recorded as a known future extension point, not a current requirement.

## 4. Storage

- **Decision**: Chroma `PersistentClient` (file-backed, under
  `rag_core/data/chroma_db/<session_id>/` or an equivalent per-session
  namespace), exactly as specified in the Build Plan.
- **Rationale**: Already a documented default in both planning docs; supports
  metadata filtering needed for citations (source file, page/sheet) without
  requiring a separate database service, keeping local-first operation simple.
- **Alternatives considered**: Postgres/pgvector is the explicitly documented
  future swap target (constitution's Technology & Architecture Constraints)
  once the project needs a shared/multi-process store — deferred, not
  required for this feature.

## 5. Testing Strategy

- **Decision**: `pytest`, with `tests/contract/` validating the `RAGEngine`
  public contract (Phase 1 contracts/), `tests/integration/` validating
  end-to-end ingest→query flows per user story, and `tests/unit/` for
  loaders/chunker/registry logic in isolation.
- **Rationale**: `pytest` is the de facto standard for this stack and is
  already implied by the plan-template's path conventions; no project-specific
  reason to deviate.

## 6. Observability

- **Decision**: Python standard library `logging`, configured to emit
  structured (JSON-formatted) records for ingestion and query events (file
  processed, chunks produced, relevance scores, model used, failures), per
  FR-015 and Principle VI. No external logging service is required for this
  feature.
- **Rationale**: Meets the structured-logging requirement without adding a
  dependency; a host application can redirect/ship these logs however it
  needs to (file, stdout → log aggregator, etc.) without `rag_core` dictating
  the destination — consistent with Principle I (no UI/host assumptions).

## 7. Evaluation Harness (for model swaps)

- **Decision**: A small, versioned fixture set of (question, expected
  source document, expected grounded/ungrounded verdict) pairs, run via a
  `pytest` marker (e.g. `@pytest.mark.eval`) against the currently configured
  `ACTIVE_MODEL` before it is promoted, per Principle VI and the Optimization
  Plan's P3 backlog item.
- **Rationale**: Enough to catch the regressions the constitution requires
  guarding against (recall + hallucination) without adopting a heavier
  third-party eval framework before the project needs one. Can be swapped for
  a dedicated tool (e.g. an open-source RAG eval framework) later without
  changing the `RAGEngine` contract.

## 8. LLM & Embedding Model Selection ("best model from Ollama/Hugging Face")

Checked directly against Ollama's model library and Hugging Face's trending
text-generation models to select current, well-supported options rather than
reusing the Build Plan's original (now dated) `llama3.1:8b` suggestion.

- **Decision — default local LLM**: `gemma3:4b` (pin exact tag, not `latest`).
  - 3.4GB footprint, 128K context window, runs on a single modest GPU or CPU —
    matches the "local-first by default" constraint and typical contributor
    hardware without requiring a high-end GPU.
  - Google's own positioning ("the current, most capable model that runs on a
    single GPU") and active maintenance (updated ~1 month prior to this
    research) make it a stronger current default than the two-years-stale
    `llama3.1:8b`/`qwen2.5:7b` options originally listed in the Build Plan.
  - A quantization-aware-trained variant (`gemma3:4b-it-qat`) is available as
    a lower-memory fallback entry in the model registry.
- **Decision — higher-capability registry option**: `gpt-oss:20b` (pinned).
  - 14GB, 128K context, OpenAI's open-weight reasoning model with native
    tool-calling and structured-output support — useful for environments with
    more GPU memory that want stronger reasoning/citation formatting than
    `gemma3:4b` without jumping to a 27B+ model.
  - Registered as an alternate `MODEL_REGISTRY` entry (Principle V), not the
    default, so operators can opt in via configuration only.
- **Decision — default embedding model**: `nomic-embed-text:v1.5` (pinned;
  same digest as `latest`, so pinning changes nothing but drift safety),
  unchanged from the Build Plan. It remains the most-pulled embedding model in
  Ollama's library by a wide margin. Its 2K-token context window comfortably
  fits the 800-character chunks used by the chunker.
  - `bge-m3` is recorded as an alternate registry entry for its
    multi-granularity retrieval strengths, should recall quality on long
    documents need tuning later.
- **Decision — Hugging Face hosted fallback** (per Principle I's "swap without
  rewrite" requirement and the constitution's documented HF fallback path):
  `meta-llama/Meta-Llama-3-8B-Instruct` via `huggingface_hub.InferenceClient`.
  Chosen over newer, much larger trending HF models (hundreds of billions of
  parameters) because it is small enough to be a realistic hosted-fallback
  cost/latency profile, widely supported, and already proven as a chat-
  completion-compatible instruct model.
- **Rollback safety**: Per Principle V, the previously active model entry
  (e.g. `llama3.1:8b`, already known-good from the original Build Plan) stays
  registered as `FALLBACK_MODEL` for at least one release cycle after
  `gemma3:4b` becomes `ACTIVE_MODEL`.
- **Alternatives considered and rejected for the default slot**: `qwen3.8:27b`
  and `qwen3.6:27b` (strong but heavier, better suited as additional registry
  tiers than the default), `deepseek-r1` (reasoning-focused but heavier and
  optimized for a different workload than grounded document QA), and raw
  trending Hugging Face models with hundreds of billions of parameters (not
  locally hostable, defeats the local-first default).

## Outstanding NEEDS CLARIFICATION

None. All Technical Context fields below are resolved by the decisions above
combined with the already-ratified constitution and planning docs.
