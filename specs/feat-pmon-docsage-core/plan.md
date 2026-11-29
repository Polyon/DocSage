# Implementation Plan: Core Backend — Modular RAG Engine

**Branch**: `feat-pmon-docsage-core` | **Date**: 2026-11-29 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/feat-pmon-docsage-core/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command. See `.specify/templates/plan-template.md` for the execution workflow.

## Summary

Build `rag_core`, an importable, UI-independent Python module that ingests
PDF/Word/Excel/text documents into a per-session, citation-preserving vector
index and answers natural-language questions strictly from that indexed
content — with explicit, distinct handling for every failure/edge case
resolved in spec.md (mismatched files, empty content, concurrent
indexing/query, model failure, mid-answer reset). The module is driven by a
`RAGConfig` the host application supplies and exposes exactly one public
surface, `RAGEngine` (`ingest`/`query`/`reset`), so the already-built
Streamlit app — and any future FastAPI/Django host — can depend on it without
being coupled to Chroma, Ollama, or any specific model. Default models are
selected in research.md §8 (`gemma3:4b` + `nomic-embed-text`, both pinned,
both runnable locally via Ollama), with a documented Hugging Face hosted
fallback and a config-only model-swap path per the constitution.

## Technical Context

**Language/Version**: Python 3.11 (research.md §1)
**Primary Dependencies**: `pypdf`/`pdfplumber`, `python-docx`, `openpyxl` (loaders); `langchain-text-splitters` (chunking); `chromadb` (vector store); `ollama` + `huggingface_hub` (model clients); `pytest` (tests)
**Storage**: Chroma `PersistentClient`, file-backed under `rag_core/data/chroma_db/<session_id>/` (research.md §4); Postgres/pgvector is the documented future swap target, not required now
**Testing**: `pytest`, split into `tests/contract/` (RAGEngine contract), `tests/integration/` (per-user-story ingest→query flows), `tests/unit/` (loaders/chunker/registry), plus an `@pytest.mark.eval` evaluation harness for model-swap regression checks (research.md §5, §7)
**Target Platform**: Cross-platform Python module (developed/validated on Windows; must also run on Linux, since it is designed to be imported into a future Linux-hosted FastAPI/Django service per the Optimization Plan)
**Project Type**: Single importable library/module (`rag_core`) plus a thin UI host (`apps/streamlit_app`) — matches "Option 1: Single project" with an added `apps/` split, not a frontend+backend web-app split, since there is no network boundary between them
**Performance Goals**: Indexing confirmation within a few seconds per typical office document (SC-001); query responses dominated by local LLM inference time, not retrieval (Chroma lookups on a per-session collection are not the bottleneck at pilot scale)
**Constraints**: Local-first/self-hosted by default (no mandatory external API calls); no module-level mutable state in `rag_core` (Principle IV); `rag_core` MUST NOT import Streamlit or any UI framework (Principle I); every model reference MUST be an exact pinned tag, never `latest` (Principle V)
**Scale/Scope**: Internal-pilot scale — multiple concurrent sessions within a single host process, each with its own modest document set (tens of files, typical office-document sizes per spec Assumptions); multi-process/horizontal scaling is an explicit non-goal of this feature (research.md §3)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. Modular, UI-Decoupled Core | `rag_core/` has zero Streamlit (or other UI) imports; `apps/streamlit_app` only calls `RAGEngine`; Chroma/Ollama are adapters behind `vectorstore.py`/`llm/client.py`, swappable without touching `RAGEngine` callers | PASS |
| II. Grounded, Citation-Backed Answers | FR-006–FR-010, FR-020, FR-021 and the `QueryResult` contract enforce context-only answers, a relevance floor, and per-document citations | PASS |
| III. Metadata Integrity Across the Pipeline | data-model.md's `Chunk.location` and FR-002–FR-004, FR-018 carry source/page/sheet metadata end-to-end with deterministic, content-hashed IDs | PASS |
| IV. Statelessness & Session Isolation | `RAGEngine` holds all state per instance, keyed by `session_id`, with no module-level mutable state in `rag_core` (research.md §3, data-model.md's `Session` entity) | PASS |
| V. Configuration-Driven Model & Dependency Swapping | `RAGConfig`-injected, pinned `MODEL_REGISTRY` entries with `ACTIVE_MODEL`/`FALLBACK_MODEL` roles (research.md §8, data-model.md's `Model Configuration` entity) | PASS |
| VI. Observability & Regression Safety | Structured logging (research.md §6) and an `@pytest.mark.eval` harness gate every model promotion (research.md §7); `RAGEngine` contract is the versioned surface (contracts/rag_engine_contract.md) | PASS |

No violations identified; Complexity Tracking is empty. Re-checked after
Phase 1 design (data-model.md, contracts/) below — still PASS, no new
violations introduced by the concrete design.

## Project Structure

### Documentation (this feature)

```text
specs/feat-pmon-docsage-core/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
│   └── rag_engine_contract.md
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
rag_core/                      # importable module — no Streamlit dependency (Principle I)
├── __init__.py                # public API: RAGEngine, RAGConfig
├── ingestion/
│   ├── loaders.py             # per-file-type extraction -> (text, metadata); content-type sniffing (FR-017)
│   ├── chunker.py              # splitting + deterministic chunk IDs (FR-003, FR-004)
│   └── pipeline.py             # orchestrates load -> chunk -> embed -> store
├── retrieval/
│   ├── embeddings.py           # wraps Ollama/HF embedding calls (model registry)
│   ├── vectorstore.py          # Chroma client: add(), search(), per-session collections
│   └── rag_chain.py            # retrieve + relevance floor + build prompt + call LLM
├── llm/
│   ├── registry.py             # MODEL_REGISTRY, ACTIVE_MODEL/FALLBACK_MODEL (Principle V)
│   └── client.py                # Ollama/HF chat completion wrapper, uniform interface
├── sessions.py                  # session registry keyed by session_id (Principle IV)
├── config.py                    # RAGConfig: model keys, chunk size, relevance floor, persist dir
└── data/
    └── chroma_db/                # persisted vector store, namespaced per session

apps/
└── streamlit_app/
    └── app.py                    # thin UI layer, imports rag_core only

tests/
├── contract/
│   └── test_rag_engine_contract.py   # validates contracts/rag_engine_contract.md
├── integration/
│   ├── test_us1_index_documents.py
│   ├── test_us2_grounded_qa.py
│   ├── test_us3_session_isolation.py
│   └── test_us4_model_swap.py
└── unit/
    ├── test_loaders.py
    ├── test_chunker.py
    └── test_registry.py

pyproject.toml                    # packaging metadata, pip-installable (Technology & Architecture Constraints)
config.example.toml               # sample RAGConfig values (quickstart.md)
```

**Structure Decision**: Single project with an explicit library/host split
(`rag_core/` + `apps/`), not a frontend+backend web-app split — there is no
network boundary between the Streamlit app and `rag_core` today, only an
in-process Python import boundary, which is exactly the boundary Principle I
requires. This is the structure already specified in the Optimization &
Future-Proofing Plan and is adopted here verbatim (research.md §2).

## Complexity Tracking

*No entries — the Constitution Check above reports no violations.*
