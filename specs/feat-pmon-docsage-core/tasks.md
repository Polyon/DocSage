# Tasks: Core Backend — Modular RAG Engine

**Input**: Design documents from `/specs/feat-pmon-docsage-core/`
**Prerequisites**: [plan.md](./plan.md) (required), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/rag_engine_contract.md](./contracts/rag_engine_contract.md), [quickstart.md](./quickstart.md)

**Tests**: Included — plan.md's Project Structure explicitly names `tests/contract/`, `tests/integration/`, and `tests/unit/` files as deliverables of this feature, so they are tasked here as regular implementation deliverables (not a strict TDD red-green gate).

**Organization**: Tasks are grouped by user story (from spec.md: US1–US4) to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3, US4)
- Paths are relative to the repository root, per plan.md's Project Structure

## Path Conventions

Single project with a library/host split (plan.md "Structure Decision"):
`rag_core/` (importable module), `apps/streamlit_app/` (thin UI host), `tests/{contract,integration,unit}/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create the `rag_core/` (with `ingestion/`, `retrieval/`, `llm/` subpackages), `apps/streamlit_app/`, and `tests/{contract,integration,unit}/` directory skeleton with `__init__.py` files, per plan.md's Project Structure
- [X] T002 Initialize `pyproject.toml` at the repo root: Python 3.11, pip-installable internal package metadata, and primary dependencies (`pypdf`, `pdfplumber`, `python-docx`, `openpyxl`, `langchain-text-splitters`, `chromadb`, `ollama`, `huggingface_hub`, `pytest`) per plan.md's Technical Context and research.md §1
- [X] T003 [P] Configure linting/formatting (ruff) and pytest settings (including an `eval` marker) in `pyproject.toml`
- [X] T004 [P] Create `config.example.toml` with default `RAGConfig` values (chunk size, relevance threshold, persist dir, `ACTIVE_MODEL=ollama:gemma3:4b`, `FALLBACK_MODEL=ollama:llama3.1:8b`, embedding `ollama:nomic-embed-text:v1.5`) per quickstart.md and research.md §8

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T005 Implement the `RAGConfig` loader in `rag_core/config.py` (model keys, chunk size, relevance floor, persist dir; loaded from a file the caller supplies — no ambient environment-variable reads) per contracts/rag_engine_contract.md's constructor preconditions
- [X] T006 [P] Implement core entity models (`Document`, `Chunk`, `Session`, `Query & Answer`, `Model Configuration`, including the `Document` status state machine) in `rag_core/models.py` per data-model.md
- [X] T007 Implement the session registry in `rag_core/sessions.py` (create/get/reset per `session_id`, `indexing_in_progress` flag, per-session Chroma collection naming) per data-model.md's Session entity and constitution Principle IV (depends on T006)
- [X] T008 [P] Implement structured logging configuration (shared module emitting JSON-formatted ingestion/query/failure records) in `rag_core/logging_config.py` per research.md §6 and FR-015
- [X] T009 Implement `MODEL_REGISTRY` with `ACTIVE_MODEL`/`FALLBACK_MODEL` roles in `rag_core/llm/registry.py`, seeded with the research.md §8 entries (`ollama:gemma3:4b`, `ollama:gpt-oss:20b`, `ollama:llama3.1:8b`, `hf:meta-llama/Meta-Llama-3-8B-Instruct`, `ollama:nomic-embed-text:v1.5`, `ollama:bge-m3:567m`), all pinned to exact tags — never `latest` (depends on T005)
- [X] T010 [P] Unit tests for registry lookup and pinned-version validation in `tests/unit/test_registry.py` (depends on T009)
- [X] T011 Implement the Chroma vector-store adapter in `rag_core/retrieval/vectorstore.py`: `get_or_create` per-session collection, `add()`, `search()` returning relevance scores (depends on T005, T007)
- [X] T012 Scaffold the `RAGEngine` class in `rag_core/__init__.py`, wiring `RAGConfig`, the session registry, the vector-store adapter, and the model registry, with `ingest()`/`query()`/`reset()` method signatures matching contracts/rag_engine_contract.md (depends on T005, T007, T009, T011)
- [X] T013 Contract test for `RAGEngine` construction in `tests/contract/test_rag_engine_contract.py::test_construction_isolates_sessions`, asserting no state from one `session_id` is reachable through another instance (depends on T012)

**Checkpoint**: Foundation ready — user story implementation can now begin.

---

## Phase 3: User Story 1 - Upload and Index Documents (Priority: P1) 🎯 MVP

**Goal**: Users can upload PDF/Word/Excel/text documents and have them parsed, chunked, and indexed with page/sheet-level citation metadata, with clear, independent handling of mismatched-type, no-text, and empty-content files.

**Independent Test**: Upload a mixed batch of a PDF, a Word document, an Excel file, and a text file; confirm all four are reported as successfully indexed, and that an unsupported or corrupted file in the same batch is reported as failed without blocking the other files.

### Implementation for User Story 1

- [ ] T014 [P] [US1] Implement PDF/Word/Excel/text loaders with content-type verification against the claimed extension in `rag_core/ingestion/loaders.py` (FR-001, FR-002, FR-017)
- [ ] T015 [P] [US1] Implement the chunker — paragraph/sentence-boundary-aware splitting, deterministic content-hash chunk IDs, and exclusion of pages/sheets with no extractable text — in `rag_core/ingestion/chunker.py` (FR-003, FR-004, FR-018)
- [ ] T016 [US1] Implement ingestion pipeline orchestration (load → verify → chunk → embed → store; independent per-file failure handling; `indexed_no_content` reporting; idempotent re-ingest by content hash) in `rag_core/ingestion/pipeline.py` (FR-004, FR-016, FR-017, FR-019; depends on T014, T015)
- [ ] T017 [US1] Wire `RAGEngine.ingest()` to the ingestion pipeline — setting `indexing_in_progress` for the session while running and clearing it on completion, returning `IngestResult`/`DocumentResult` per contracts/rag_engine_contract.md (depends on T016)
- [ ] T018 [P] [US1] Unit tests for loaders (per format, mismatched-type rejection, empty/no-text detection) in `tests/unit/test_loaders.py` (depends on T014)
- [ ] T019 [P] [US1] Unit tests for the chunker (boundary preservation, deterministic IDs, idempotent re-chunking, no-text exclusion) in `tests/unit/test_chunker.py` (depends on T015)
- [ ] T020 [US1] Contract tests for `ingest()` in `tests/contract/test_rag_engine_contract.py` (`IngestResult` shape, per-file independent failure, re-ingest idempotency) (depends on T017)
- [ ] T021 [US1] Integration test covering all 5 User Story 1 acceptance scenarios in `tests/integration/test_us1_index_documents.py` (depends on T017)

**Checkpoint**: User Story 1 is fully functional and independently testable — documents can be uploaded and indexed with correct metadata and failure handling.

---

## Phase 4: User Story 2 - Ask Grounded Questions With Citations (Priority: P2)

**Goal**: Users ask natural-language questions and receive answers built only from indexed content, with citations to every contributing source file/page/sheet, and distinct, clear responses for every non-answer case.

**Independent Test**: With a known set of documents already indexed, ask a question whose answer exists in the documents and verify the answer text is accompanied by the correct source file and page/sheet; separately, ask a question with no supporting content and verify the system says so instead of guessing.

### Implementation for User Story 2

- [ ] T022 [P] [US2] Implement the embeddings wrapper, using the active embedding model from `MODEL_REGISTRY`, in `rag_core/retrieval/embeddings.py` (depends on T009)
- [ ] T023 [P] [US2] Implement the LLM chat-completion client wrapper (uniform interface over Ollama/HF) in `rag_core/llm/client.py` (depends on T009)
- [ ] T024 [US2] Implement `rag_chain`: retrieve top-k candidates, apply the relevance floor, build a context-only prompt, generate the answer, assemble multi-document citations, and produce all five `QueryResult` statuses (`answered`/`indexing_in_progress`/`no_documents_indexed`/`no_match_found`/`model_error`) in `rag_core/retrieval/rag_chain.py` (FR-006–FR-010, FR-020, FR-021, FR-022, FR-023; depends on T022, T023, T011, T007)
- [ ] T025 [US2] Wire `RAGEngine.query()` to `rag_chain` per contracts/rag_engine_contract.md (depends on T024)
- [ ] T026 [US2] Contract tests for `query()` in `tests/contract/test_rag_engine_contract.py` covering all five `QueryResult` statuses (depends on T025)
- [ ] T027 [US2] Integration test covering all 7 User Story 2 acceptance scenarios in `tests/integration/test_us2_grounded_qa.py` (depends on T025)

**Checkpoint**: User Stories 1 AND 2 both work independently — documents can be indexed, then asked about, with grounded and cited (or clearly declined) answers.

---

## Phase 5: User Story 3 - Use the System Safely With Other Concurrent Users (Priority: P3)

**Goal**: Multiple concurrent sessions never see each other's documents, answers, or citations, and a session reset is clean and self-contained even mid-answer.

**Independent Test**: Start two separate sessions, index a different, distinct document set in each, and confirm that questions asked in session A only ever return content and citations from session A's documents, never session B's — even when both operations happen at the same time.

### Implementation for User Story 3

- [ ] T028 [US3] Implement `RAGEngine.reset()`: delete the session's documents/chunks/vector collection only, and handle the in-flight-answer completion-or-clean-discard semantics, per contracts/rag_engine_contract.md (FR-012, FR-024; depends on T012, T025)
- [ ] T029 [US3] Audit and harden session-scoped filtering across `ingest()`/`query()`/`reset()` so no cross-session data is ever reachable (FR-011; depends on T017, T025, T028)
- [ ] T030 [US3] Contract tests for `reset()` in `tests/contract/test_rag_engine_contract.py` (session-only deletion, in-flight-answer handling) (depends on T028)
- [ ] T031 [US3] Integration test covering all 3 User Story 3 acceptance scenarios (concurrent isolated sessions, isolated reset, reset during in-flight answer) in `tests/integration/test_us3_session_isolation.py` (depends on T029)

**Checkpoint**: User Stories 1, 2, AND 3 all work independently — the system is safe for concurrent multi-user use.

---

## Phase 6: User Story 4 - Swap the Active AI Model Without a Code Change (Priority: P4)

**Goal**: An operator changes the active LLM or embedding model through configuration alone, with a documented rollback path.

**Independent Test**: With the system already running against one model, change only the active-model configuration value to a different registered model and confirm subsequent questions are answered using the newly selected model, then revert the configuration and confirm the system returns to the original model's behavior.

### Implementation for User Story 4

- [ ] T032 [US4] Implement config-only `ACTIVE_MODEL`/`FALLBACK_MODEL` switching (re-reading the registry selection without a code change) in `rag_core/llm/registry.py` (FR-014; depends on T009)
- [ ] T033 [US4] Extend `tests/unit/test_registry.py` with swap/rollback scenarios (switch active model, revert to fallback) (depends on T032, T010)
- [ ] T034 [US4] Implement the `@pytest.mark.eval` evaluation harness fixture set (question / expected-source / expected grounded-or-not verdict triples) run against the configured `ACTIVE_MODEL`, per research.md §7 and constitution Principle VI (depends on T025)
- [ ] T035 [US4] Integration test covering both User Story 4 acceptance scenarios (switch active model, revert after misbehavior) in `tests/integration/test_us4_model_swap.py` (depends on T032)

**Checkpoint**: All four user stories are independently functional; models can be swapped safely via configuration alone.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] T036 [P] Wire `apps/streamlit_app/app.py` to `RAGEngine` only (no direct access to `rag_core` submodules), for manual end-to-end validation (depends on T017, T025, T028)
- [ ] T037 [P] Documentation pass: update `README.md` and `docs/` references to point at the implemented `rag_core` package and quickstart.md (depends on T017, T025, T028)
- [ ] T038 Run quickstart.md validation end-to-end (venv creation, model pulls, ingest/query/reset smoke test) (depends on T017, T025, T028, T036)
- [ ] T039 [P] Run a ruff lint/format pass across `rag_core/`, `apps/`, and `tests/` (depends on T017, T025, T028, T032)
- [ ] T040 Verify SC-001 (indexing latency), SC-002/SC-007 (citation accuracy and multi-document coverage), and SC-008 (clear error on model failure) with lightweight timing/assertion checks (depends on T021, T027)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **User Stories (Phase 3–6)**: All depend on Foundational phase completion
  - US1 has no dependency on US2–US4
  - US2 depends on indexed content existing, which only US1's *implementation* (not a completed US1 phase) provides — in practice, implement in priority order (US1 → US2 → US3 → US4) since each later story's integration tests assume the prior story's capability is present
  - US3 depends on US1 (ingest) and US2 (query) already being wired, since it hardens and tests isolation across both
  - US4 depends on the registry built in Foundational and on `query()` existing (US2) for its integration test
- **Polish (Phase 7)**: Depends on US1, US2, and US3 being complete; T039/T040 also depend on US4 where noted

### Within Each User Story

- Loaders/chunker/embeddings/LLM-client building blocks before the orchestration layer that wires them together
- Orchestration layer before wiring `RAGEngine`'s public method
- `RAGEngine` method wiring before that method's contract and integration tests
- Story complete before moving to the next priority

### Parallel Opportunities

- All Setup tasks marked [P] (T003, T004) can run in parallel
- Foundational tasks marked [P] (T006, T008, T010) can run in parallel with each other, subject to their own listed dependencies
- Within US1: T014 and T015 (different files) can run in parallel; T018 and T019 (different test files) can run in parallel
- Within US2: T022 and T023 (different files) can run in parallel
- Within Polish: T036, T037, T039 (different files) can run in parallel

---

## Parallel Example: User Story 1

```bash
# Launch the two independent building blocks for User Story 1 together:
Task: "Implement PDF/Word/Excel/text loaders with content-type verification in rag_core/ingestion/loaders.py"
Task: "Implement the chunker with deterministic chunk IDs in rag_core/ingestion/chunker.py"

# Once both land, launch their unit tests together:
Task: "Unit tests for loaders in tests/unit/test_loaders.py"
Task: "Unit tests for the chunker in tests/unit/test_chunker.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Run `tests/integration/test_us1_index_documents.py` and the quickstart.md ingest steps independently
5. Demo: documents upload and index correctly, with citation metadata and failure handling, even with no query capability yet

### Incremental Delivery

1. Setup + Foundational → Foundation ready
2. Add User Story 1 → validate independently → MVP demo (indexing only)
3. Add User Story 2 → validate independently → demo (grounded, cited Q&A)
4. Add User Story 3 → validate independently → demo (safe for concurrent users)
5. Add User Story 4 → validate independently → demo (config-only model swap)
6. Polish → full quickstart.md validation, lint, docs

### Parallel Team Strategy

With multiple developers, once Foundational is done, US1 and the Foundational-only parts of US2 (embeddings/LLM client, T022/T023) can start in parallel since they touch disjoint files — but `rag_chain` (T024) and anything in US3/US4 should wait until the story they build on is wired, per the Dependencies section above.
