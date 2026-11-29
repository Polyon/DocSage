# Data Model: Core Backend — Modular RAG Engine

Derived from the Key Entities in [spec.md](./spec.md) and the decisions in
[research.md](./research.md). This describes the conceptual shape of each
entity — field names and types here are the contract other designers/tasks
should code against; exact in-memory representation (dataclass, dict,
Pydantic model, etc.) is an implementation detail left to `/speckit.tasks`.

## Document

Represents one uploaded file within a session.

| Field | Type | Notes |
|---|---|---|
| `document_id` | string | Deterministic, derived from `session_id` + file content hash (FR-004) |
| `session_id` | string | Owning session (Principle IV) |
| `file_name` | string | Original uploaded file name |
| `format` | enum (`pdf`, `docx`, `xlsx`, `txt`) | Drives which loader is used (FR-001) |
| `uploaded_at` | datetime | |
| `status` | enum (`pending`, `indexed`, `indexed_no_content`, `rejected`, `failed`) | See state transitions below |
| `status_reason` | string, optional | Populated for `rejected`/`failed`/`indexed_no_content` (FR-016, FR-017, FR-019) |
| `chunk_count` | integer | Number of chunks produced; `0` for `indexed_no_content` |

**State transitions**:

```
pending ──► indexed              (normal path: usable text extracted and chunked)
pending ──► indexed_no_content   (parsed successfully, zero usable chunks — FR-019)
pending ──► rejected             (content does not match claimed type — FR-017)
pending ──► failed               (unsupported extension or parse error — FR-016)
```

Re-ingesting an unchanged document (same `session_id` + content hash) MUST be
idempotent: the existing `Document`/`Chunk` records are left as-is rather than
duplicated (FR-004, SC-006).

## Chunk

A retrievable unit of text derived from a `Document`.

| Field | Type | Notes |
|---|---|---|
| `chunk_id` | string | Deterministic hash of `document_id` + chunk content + offset (FR-004) |
| `document_id` | string | Parent document reference |
| `session_id` | string | Denormalized for query-time isolation filtering (Principle IV) |
| `file_name` | string | Denormalized from the parent `Document` so a search hit can be cited without a second lookup (FR-010) |
| `text` | string | Chunk content |
| `location` | object `{page?: int, sheet?: string, section?: string}` | At least one populated per format (FR-002) |
| `embedding` | vector\<float\> | Produced by the active embedding model |

A page/sheet/section that yields no extractable text MUST NOT produce a
`Chunk` (FR-018) — it is recorded only in the parent `Document`'s
`status_reason`, not indexed as blank content.

## Session

The isolation boundary described in Principle IV.

| Field | Type | Notes |
|---|---|---|
| `session_id` | string | Caller-supplied/opaque identifier (host app owns identity/auth — see spec Assumptions) |
| `created_at` | datetime | |
| `indexing_in_progress` | boolean | When `true`, `query()` MUST be refused per FR-022 |
| `document_ids` | string[] | Documents currently owned by this session |

Resetting a session (FR-012) removes all of its `Document`/`Chunk` records and
clears `indexing_in_progress`/`document_ids`, without touching any other
session's data (US3).

## Query & Answer

A single question/answer exchange.

| Field | Type | Notes |
|---|---|---|
| `query_id` | string | |
| `session_id` | string | |
| `question` | string | |
| `candidate_chunks` | `{chunk_id, relevance_score}[]` | All chunks retrieved before thresholding (FR-006) |
| `qualifying_chunks` | `{chunk_id, relevance_score}[]` | Subset at/above the relevance floor (FR-007) |
| `answer_text` | string | Either a grounded answer or the "not found" / "nothing indexed yet" message (FR-008, FR-009, FR-020) |
| `citations` | `{document_id, file_name, location}[]` | One entry per qualifying source document referenced in the answer; MUST cover every contributing document, not just the top match (FR-010, FR-021) |
| `model_used` | string | The `ACTIVE_MODEL` identifier at the time of generation (supports FR-015 diagnostics) |
| `created_at` | datetime | |

**Distinguished empty-result states** (FR-020): `answer_text` takes one of
three distinct forms —
1. a grounded answer with non-empty `citations`,
2. "nothing has been indexed yet for this session" (when `document_ids` for
   the session is empty), or
3. "could not find this in the uploaded documents" (when indexed content
   exists but nothing clears the relevance floor).

## Model Configuration

Describes the active/fallback LLM and embedding model selection (Principle V).

| Field | Type | Notes |
|---|---|---|
| `role` | enum (`active`, `fallback`) | Exactly one `active` LLM and one `active` embedding model at a time |
| `kind` | enum (`llm`, `embedding`) | |
| `model_key` | string | Registry key, e.g. `ollama:gemma3:4b` (research.md §8) |
| `provider` | enum (`ollama`, `hf`) | |
| `pinned_version` | string | Exact tag/version, never `latest` (Principle V) |

Switching `active` from one registered `model_key` to another is a
configuration-only operation (FR-014); the previous `active` entry is kept
registered with `role: fallback` for at least one release cycle.

## Relationships

```
Session 1──* Document 1──* Chunk
Session 1──* Query&Answer *──* Chunk   (via qualifying_chunks / candidate_chunks)
Model Configuration (global, not per-session)
```
