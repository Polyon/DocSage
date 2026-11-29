<!--
Sync Impact Report
Version change: template (unratified) → 1.0.0
Rationale: Initial ratification of the project constitution. Treated as MINOR→1.0.0
  baseline rather than a PATCH since this establishes the full principle set for
  the first time (no prior ratified version existed).
Modified principles: n/a (initial definition)
Added sections:
  - Core Principles I–VI (Modular UI-Decoupled Core; Grounded Citation-Backed
    Answers; Metadata Integrity Across the Pipeline; Statelessness & Session
    Isolation; Configuration-Driven Model & Dependency Swapping; Observability &
    Regression Safety)
  - Technology & Architecture Constraints
  - Development Workflow & Quality Gates
  - Governance
Removed sections: none (all template placeholder sections replaced)
Templates requiring updates:
  - .specify/templates/plan-template.md ✅ no changes needed (Constitution Check
    gate is generic/data-driven; reads principles from this file at plan time)
  - .specify/templates/spec-template.md ✅ no changes needed (format is project-
    agnostic; no principle-specific placeholders to reconcile)
  - .specify/templates/tasks-template.md ✅ no changes needed (task categories
    already generic enough to host P0–P3 style prioritization)
  - README.md ✅ already consistent with Principle I (describes DocSage as a
    modular, pluggable RAG backend)
Follow-up TODOs: none
-->

# DocSage Constitution

## Core Principles

### I. Modular, UI-Decoupled Core
The RAG core (`rag_core`) MUST be importable and runnable as a standalone
module/service, independent of any UI framework. `rag_core` MUST NOT import
Streamlit (or any other UI framework) at any layer. Streamlit, FastAPI, Django,
or any other host application MUST interact with the core only through the
public `RAGEngine` API (`ingest()`, `query()`, `reset()`); callers MUST NOT
reach into `vectorstore.py`, `llm/client.py`, or other internals directly.
Swapping an underlying implementation (e.g., Chroma → pgvector, Ollama → a
hosted LLM) MUST be achievable by replacing the adapter behind the existing
interface, without changing ingestion, retrieval orchestration, or UI code.
Rationale: DocSage is explicitly planned to become an importable backend
module inside a larger application; a UI or vector/LLM-provider dependency
baked into the core would make that integration a rewrite instead of a swap.

### II. Grounded, Citation-Backed Answers (NON-NEGOTIABLE)
The system MUST answer questions using only retrieved document context; when
the context does not support an answer, it MUST say so explicitly rather than
generate unsupported content. Every factual claim in a generated answer MUST
be attributable to a specific source file and, where available, a page number
or sheet name. Retrieved chunks scoring below a defined similarity-score floor
MUST be excluded from the generation context before the LLM is called.
Rationale: Source-cited, grounded answers are DocSage's core value
proposition; ungrounded generation or missing a similarity floor is a known
hallucination risk explicitly called out as a blocking (P0) defect.

### III. Metadata Integrity Across the Pipeline
Every loader MUST attach source filename and the finest-grained location
metadata available for its format (page number for PDFs, sheet name for
Excel, paragraph/section context for Word) to every extracted text unit. This
metadata MUST be preserved unchanged through chunking, embedding, storage, and
retrieval, and MUST be surfaced back to the user alongside any answer. Chunk
identifiers MUST be derived deterministically (e.g., content hash of source +
offset) rather than positional counters that reset per batch, so re-indexing
is idempotent and safe. Table-structured formats (e.g., Excel sheets) MUST
preserve row/column structure rather than being flattened into a single text
blob.
Rationale: Citations are only as trustworthy as the metadata backing them;
losing location metadata or resetting chunk IDs breaks citations and corrupts
re-indexing, both identified as concrete defects in the build and
optimization plans.

### IV. Statelessness & Session Isolation
`rag_core` MUST NOT hold module-level mutable state. All per-user or
per-session state (vector collections, conversation context, configuration)
MUST live in explicit `RAGEngine` instances keyed by a `session_id`. Vector
store collections and any other per-user resources MUST be isolated such that
documents or retrieval results from one session or user are never visible to
another.
Rationale: A shared global vector collection leaking data across concurrent
users is a known defect; a module intended to be imported into a
multi-request host process must be safe to call concurrently from multiple
sessions without cross-contamination.

### V. Configuration-Driven Model & Dependency Swapping
Selection of the active LLM and embedding model MUST be driven by a model
registry plus a single active-model configuration value (e.g.,
`ACTIVE_MODEL`), never by editing call sites in code. Model versions/tags MUST
be pinned explicitly (e.g., `llama3.1:8b`, not `llama3.1:latest`) so behavior
does not silently drift on a routine model pull. Every model change MUST
retain the previous model as a `FALLBACK_MODEL` (or equivalent) for at least
one release cycle to enable immediate rollback via a single configuration
change.
Rationale: Future-proof model swapping — adding or upgrading an LLM/embedding
model as a config change rather than a code rewrite — is a stated goal of the
project, and unpinned "latest" tags or hard-coded model references defeat
that goal and silently change behavior.

### VI. Observability & Regression Safety
Ingestion and query operations MUST emit structured logs sufficient to
diagnose a failure without interactively reproducing it. Any change to the
active LLM or embedding model MUST be validated against an evaluation set
covering retrieval recall and hallucination/groundedness before being
promoted to `ACTIVE_MODEL`. The public `RAGEngine` contract MUST be treated as
a versioned (semver) interface: changes that alter method signatures or
observable behavior of `ingest()`, `query()`, or `reset()` require a MAJOR
version bump of the `rag_core` package.
Rationale: Without an eval harness, a model swap can silently regress answer
quality; without a versioned contract, any interface change becomes a
breaking change for every team already depending on `rag_core`.

## Technology & Architecture Constraints

- **Parsing**: Format-specific extraction only (`pypdf`/`pdfplumber` for PDF,
  `python-docx` for Word, `openpyxl` for Excel, native read for text) — a
  generic loader that loses page/row-level metadata MUST NOT be used, per
  Principle III.
- **Chunking**: Semantic-boundary-aware splitting (e.g.,
  `RecursiveCharacterTextSplitter` or an equivalent that respects
  paragraph/sentence boundaries) over fixed-size splitting.
- **Embeddings & LLM**: Self-hosted/local-first by default (Ollama models),
  with a hosted inference API (e.g., Hugging Face) as an explicitly
  documented fallback behind the same interface — never as a hidden
  alternate code path.
- **Vector store**: Chroma (persistent client) is the default; swapping to a
  metadata-filtering-capable alternative (e.g., Postgres/pgvector) MUST be
  possible by replacing the vector-store adapter only, per Principle I.
- **Package boundary**: `rag_core/` (no UI dependency; the subject of
  Principles I, IV, V, VI) is distinct from `apps/` (thin UI hosts such as the
  Streamlit app). The only cross-boundary surface is the `RAGEngine` public
  API.
- **Distribution**: `rag_core` MUST be distributable as an internally
  pip-installable package. Config (model keys, chunk size, persist path) MUST
  be injected by the host application rather than read from ambient/global
  environment variables inside `rag_core`, so it remains embeddable in a
  multi-tenant host.

## Development Workflow & Quality Gates

- New or outstanding defects and enhancements MUST be triaged into priority
  tiers consistent with the project's backlog model: P0 (data integrity /
  safety, e.g., session isolation, similarity floor, chunk ID stability), P1
  (performance/throughput), P2 (retrieval quality/precision), P3
  (observability/regression tooling). P0 items block release of a given
  phase.
- The `rag_core` package boundary and public `RAGEngine` contract MUST exist
  before any external team or consuming project begins integrating against
  it; extracting the module boundary after external integration has started
  turns every subsequent interface change into a breaking change and MUST be
  avoided.
- For spec-driven feature work, the Constitution Check gate in
  `.specify/templates/plan-template.md` MUST pass before implementation
  proceeds; any necessary deviation MUST be recorded with justification in
  that plan's Complexity Tracking table rather than silently bypassed.

## Governance

This constitution supersedes ad hoc practice for DocSage. The documents in
`docs/` (Build Plan, Optimization & Future-Proofing Plan) provide
implementation detail and MUST conform to the principles here; where they
conflict, this constitution governs and the docs MUST be updated to match.

Amendments require: (1) a documented rationale for the change, (2) a version
bump following the semantic versioning policy below, and (3) a check of
dependent templates (`plan-template.md`, `spec-template.md`,
`tasks-template.md`) and runtime guidance docs (`README.md`) for now-outdated
references, with updates applied in the same change.

Versioning policy:
- **MAJOR**: Backward-incompatible removal or redefinition of a principle or
  governance rule.
- **MINOR**: A new principle or section is added, or existing guidance is
  materially expanded.
- **PATCH**: Clarifications, wording, typo fixes, or other non-semantic
  refinements.

All feature plans and pull requests MUST verify compliance with these
principles. Unresolved violations MUST be justified in a Complexity Tracking
table or the change MUST be rejected/reworked. Use `README.md` for a
one-line statement of project purpose that MUST stay consistent with
Principle I.

**Version**: 1.0.0 | **Ratified**: 2026-11-22 | **Last Amended**: 2026-11-22
