# Contract: `RAGEngine` Public API

This is the single interface surface that any host application (Streamlit app,
future FastAPI/Django service, internal CLI) is permitted to depend on, per
constitution Principle I and FR-013. No other `rag_core` module (`loaders`,
`vectorstore`, `llm/client`, etc.) is part of this contract.

Changes to the signatures or observable behavior below require a MAJOR
version bump of the `rag_core` package (Principle VI).

## `RAGEngine(session_id: str, config: RAGConfig)`

Constructs (or returns, if cached by the host's session registry — see
research.md §3) an engine instance scoped to one session.

- **Preconditions**: `session_id` is a non-empty, caller-supplied identifier.
  `config` is a fully-populated `RAGConfig` (model keys, chunk size,
  persist path, relevance threshold) — `rag_core` does not read ambient
  environment variables for these values (Technology & Architecture
  Constraints).
- **Postconditions**: A session-isolated vector collection exists (created if
  absent) and no state from any other `session_id` is reachable through this
  instance (Principle IV).

## `engine.ingest(file_paths: list[str]) -> IngestResult`

- **Behavior**: For each path, verify actual content against the claimed type
  (FR-017), load → chunk → embed → store. Each file's outcome is independent:
  one file's rejection/failure MUST NOT abort processing of the others
  (FR-016).
- **While running**: `indexing_in_progress` is `true` for this session; calls
  to `query()` on the same session MUST be refused until `ingest()` returns
  (FR-022).
- **Returns** — `IngestResult`:
  ```
  IngestResult:
    results: DocumentResult[]   # one per input file_path, in input order
  DocumentResult:
    document_id: str
    file_name: str
    status: "indexed" | "indexed_no_content" | "rejected" | "failed"
    status_reason: str | None  # required when status != "indexed"
    chunk_count: int
  ```
- **Idempotency**: Re-ingesting a file whose content hash already exists for
  this session MUST NOT create duplicate chunks (FR-004); the returned
  `DocumentResult` reflects the existing record.
- **Errors**: Only raised for conditions the caller cannot act on per-file
  (e.g. the persistence layer itself is unavailable). Per-file problems are
  reported via `DocumentResult.status`, never as a raised exception that
  drops the rest of the batch.

## `engine.query(question: str, top_k: int = 4) -> QueryResult`

- **Behavior**:
  1. If `indexing_in_progress` is `true` for this session, return immediately
     with `status: "indexing_in_progress"` and no LLM call (FR-022).
  2. If this session has no indexed documents at all, return
     `status: "no_documents_indexed"` (FR-020) — distinct from case 4.
  3. Retrieve up to `top_k` candidate chunks ranked by relevance (FR-006);
     drop any below the configured relevance floor (FR-007).
  4. If no chunks qualify, return `status: "no_match_found"` with
     `answer_text` set to the "not found in the uploaded documents" message
     (FR-009) — distinct from case 2.
  5. Otherwise, generate an answer using only qualifying chunks as context
     (FR-008), covering every contributing document in `citations`, not just
     the single best match (FR-021).
  6. If the active model is unavailable or fails while generating, return
     `status: "model_error"` with a clear error message (FR-023) rather than
     a fabricated answer.
- **Returns** — `QueryResult`:
  ```
  QueryResult:
    status: "answered" | "indexing_in_progress" | "no_documents_indexed"
          | "no_match_found" | "model_error"
    answer_text: str
    citations: Citation[]        # empty unless status == "answered"
    model_used: str | None
  Citation:
    document_id: str
    file_name: str
    location: { page?: int, sheet?: str, section?: str }
  ```

## `engine.reset() -> None`

- **Behavior**: Deletes this session's documents, chunks, and vector
  collection only; other sessions are unaffected (FR-012, US3).
- **Concurrency**: If an answer is still being generated for this session
  when `reset()` is called, the in-flight `query()` call is either allowed to
  complete before the reset is applied, or is abandoned so the reset can
  complete immediately — either way the session MUST end in a clean, fully
  reset state, never a partial one (FR-024).

## Cross-cutting guarantees (apply to all three methods)

- No method call for one `session_id` can read or mutate data belonging to
  another `session_id` (Principle IV, FR-011).
- No method depends on Streamlit or any other UI framework being present
  (Principle I).
- Every call logs enough structured detail (what was requested, what
  happened, timing, failures) to diagnose issues after the fact without
  interactive reproduction (FR-015, Principle VI).
