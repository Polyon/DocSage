# Feature Specification: Core Backend — Modular RAG Engine

**Feature Branch**: `feat-pmon-docsage-core`  
**Created**: 2026-11-22  
**Status**: Draft  
**Input**: User description: "Core backend: modular RAG engine for document ingestion, retrieval, and grounded question answering"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Upload and Index Documents (Priority: P1)

A user uploads one or more documents (PDF, Word, Excel, or plain text) to build a
searchable knowledge base. The system extracts the text, preserves exactly where
each piece of text came from (file, page, or sheet), and stores it so it can later
be searched and cited.

**Why this priority**: Nothing else in this system works without content to
search. Indexing is the foundation every other capability depends on, and it is
independently demonstrable and valuable on its own (a user can confirm their
documents were understood and stored correctly before ever asking a question).

**Independent Test**: Upload a mixed batch of a PDF, a Word document, an Excel
file, and a text file; confirm all four are reported as successfully indexed, and
that an unsupported or corrupted file in the same batch is reported as failed
without blocking the other files.

**Acceptance Scenarios**:

1. **Given** no documents have been indexed yet, **When** a user uploads a
   supported PDF, Word, Excel, and text file together, **Then** the system
   confirms each file was indexed and ready for querying.
2. **Given** a document was already indexed, **When** the same document is
   uploaded again unchanged, **Then** the system does not create duplicate or
   conflicting entries for it.
3. **Given** a batch containing one corrupted or unsupported file alongside
   valid files, **When** the batch is submitted, **Then** the valid files are
   indexed successfully and the problem file is reported clearly as failed.
4. **Given** a file's actual content does not match its claimed type (e.g., a
   renamed file), **When** it is uploaded, **Then** the system rejects that
   specific file with a clear reason while the rest of the batch still
   indexes normally.
5. **Given** a document produces no usable text after extraction (e.g., an
   empty file or an image-only scanned document), **When** it is uploaded,
   **Then** the system reports it as indexed with no usable content rather
   than silently succeeding or blocking the rest of the batch.

---

### User Story 2 - Ask Grounded Questions With Citations (Priority: P2)

A user asks a natural-language question about their indexed documents and
receives an answer built only from the content of those documents, along with a
clear reference to which file (and page or sheet) supports each part of the
answer.

**Why this priority**: This is the core value delivered to an end user — turning
indexed content into trustworthy, verifiable answers. It depends on User Story 1
providing indexed content but is the capability users actually came for.

**Independent Test**: With a known set of documents already indexed, ask a
question whose answer exists in the documents and verify the answer text is
accompanied by the correct source file and page/sheet; separately, ask a
question with no supporting content and verify the system says so instead of
guessing.

**Acceptance Scenarios**:

1. **Given** indexed documents contain the answer to a question, **When** the
   user asks that question, **Then** the system returns an answer along with the
   specific source file and page/sheet backing each claim in the answer.
2. **Given** indexed documents do not contain information relevant to a
   question, **When** the user asks that question, **Then** the system clearly
   states it could not find the answer in the uploaded documents, rather than
   fabricating one.
3. **Given** a question only weakly matches indexed content, **When** the
   system retrieves candidate passages, **Then** passages below the
   configured relevance threshold are excluded from the answer and do not
   appear as citations.
4. **Given** no documents have been indexed yet for a session, **When** a
   question is asked in that session, **Then** the system clearly states
   nothing has been indexed yet, rather than returning a "no relevant match"
   response.
5. **Given** indexed content relevant to a question exists in more than one
   document, **When** the user asks that question, **Then** the answer
   includes supporting content and citations from every qualifying document,
   not just the single best match.
6. **Given** indexing is currently in progress for a session, **When** a
   question is asked in that same session, **Then** the system indicates that
   question answering is temporarily unavailable until indexing completes.
7. **Given** the active model is unavailable or fails while generating an
   answer, **When** a question is asked, **Then** the system reports a clear,
   explicit error rather than silently failing or fabricating an answer.

---

### User Story 3 - Use the System Safely With Other Concurrent Users (Priority: P3)

Multiple users upload their own documents and ask questions around the same
time without ever seeing each other's documents, answers, or citations.

**Why this priority**: Without this guarantee the system is unsafe to run with
more than one user at a time, which blocks any real (even internal pilot)
deployment, but it is a safety property layered on top of Stories 1 and 2
rather than new end-user-facing functionality.

**Independent Test**: Start two separate sessions, index a different, distinct
document set in each, and confirm that questions asked in session A only ever
return content and citations from session A's documents, never session B's —
even when both operations happen at the same time.

**Acceptance Scenarios**:

1. **Given** two different users each indexed their own documents, **When**
   either user asks a question, **Then** only that user's own indexed content
   can appear in the answer or citations.
2. **Given** one user clears/resets their own session, **When** the reset
   completes, **Then** only that user's indexed data is removed and other
   users' data and ongoing sessions are unaffected.
3. **Given** an answer is still being generated for a session, **When** that
   session is reset, **Then** the system either completes the in-flight
   answer before applying the reset or cleanly discards it, without leaving
   the session in a partial or inconsistent state.

---

### User Story 4 - Swap the Active AI Model Without a Code Change (Priority: P4)

An operator changes which language model or embedding model the system uses —
for example to upgrade to a newer model or roll back after a problem — by
changing a configuration value, not by modifying or redeploying code.

**Why this priority**: This protects the system's long-term maintainability
and keeps it future-proof, but it is an operational capability rather than a
day-one, end-user-facing requirement, so it can be delivered after the core
ingestion/query/safety stories.

**Independent Test**: With the system already running against one model,
change only the active-model configuration value to a different registered
model and confirm subsequent questions are answered using the newly selected
model, then revert the configuration and confirm the system returns to the
original model's behavior.

**Acceptance Scenarios**:

1. **Given** more than one model is registered for use, **When** an operator
   changes the active-model configuration value, **Then** subsequent
   questions are answered using the newly selected model without any code
   change or redeployment.
2. **Given** a newly activated model is misbehaving, **When** the operator
   reverts the configuration to the previous model, **Then** the system
   resumes answering with the previous model immediately.

---

### Edge Cases

- **Unsupported or mismatched file type** (e.g., a renamed or corrupted file
  whose content does not match its claimed type): the system verifies the
  file's actual content rather than trusting its name or extension alone, and
  rejects only that file with a clear reason — the rest of the batch still
  indexes normally.
- **Page, sheet, or section with no extractable text** (e.g., a scanned image
  with no text layer): excluded from the indexed content rather than stored as
  blank text, and the gap is reported so the user knows that part of the
  document contributed nothing. Recovering text from such content (e.g., via
  optical recognition) is a future enhancement, not required for this
  feature.
- **Empty document, or a document with no content after extraction**: reported
  explicitly as indexed with no usable content, rather than silently
  succeeding as if fully indexed or being treated as a failure that blocks the
  rest of the batch.
- **Question asked before any documents have been indexed**: the system tells
  the user nothing has been indexed yet, distinct from the "no relevant match
  found" response used once content exists but doesn't answer the question.
- **Question answerable from multiple source documents**: the system includes
  supporting content and citations from every qualifying source document, not
  just the single best match, rather than discarding equally relevant
  information just because it comes from a different file.
- **Indexing in progress for a session when a question is asked in that same
  session**: question answering for that session is temporarily disabled
  until indexing completes, rather than running a query against a
  partially-indexed, possibly inconsistent knowledge base.
- **Active model unavailable or failing at answer time**: the system reports a
  clear, explicit error to the user rather than silently failing, retrying
  indefinitely, or fabricating an answer.
- **Session reset requested while an answer is still being generated for that
  session**: the in-flight answer is allowed to finish if that is still
  possible; otherwise the reset proceeds and the session restarts cleanly,
  discarding the partial in-flight result rather than leaving the session in
  an inconsistent state.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST accept and parse documents in PDF, Word (.docx),
  Excel (.xlsx), and plain text (.txt) formats.
- **FR-002**: System MUST extract, for every unit of text taken from a
  document, the source file name and the most precise location available for
  that format (page number for PDF, sheet name for Excel; a meaningful
  section/paragraph reference for Word and plain text).
- **FR-003**: System MUST split extracted text into retrieval-sized chunks
  while keeping paragraph/sentence boundaries intact where possible, and MUST
  carry the source file name and location metadata through to every resulting
  chunk unchanged.
- **FR-004**: System MUST assign every chunk a deterministic identifier
  derived from its content and source so that re-indexing an unchanged
  document does not create duplicate or conflicting entries.
- **FR-005**: System MUST convert each chunk into a form that supports
  similarity-based search (embeddings) and store it, together with its
  metadata, in a persistent index that survives restarts.
- **FR-006**: System MUST, given a natural-language question, retrieve the
  indexed chunks most relevant to that question, ranked by relevance.
- **FR-007**: System MUST exclude retrieved chunks whose relevance score falls
  below a configurable minimum threshold from being used to produce an answer
  or cited as a source.
- **FR-008**: System MUST generate answers using only the qualifying retrieved
  chunks as supporting context, and MUST NOT introduce information that is not
  present in that context.
- **FR-009**: System MUST respond with an explicit "not found in the uploaded
  documents" style message whenever no qualifying context supports an answer,
  instead of producing an unsupported answer.
- **FR-010**: System MUST return, together with every generated answer, the
  source file name and page/sheet location backing each claim in that answer.
- **FR-011**: System MUST isolate indexed documents, retrieval results, and
  generated answers per session so that no session can access or be
  influenced by another session's data.
- **FR-012**: System MUST allow a session to reset/clear its own indexed data
  on request, without affecting any other session's data.
- **FR-013**: System MUST expose document indexing, question answering, and
  session reset as a single, stable interface usable by any calling
  application, without requiring that caller to depend on a specific user
  interface technology.
- **FR-014**: System MUST allow the active language model and the active
  embedding model to be changed through configuration rather than through code
  changes, and MUST support keeping a previously active model available so a
  change can be reversed.
- **FR-015**: System MUST record enough operational detail about ingestion
  and query activity (what was processed, what was asked, what failed and
  why) to diagnose problems after the fact without needing to reproduce them
  interactively.
- **FR-016**: System MUST report unsupported file types and files that fail to
  parse as clearly failed items, without that failure interrupting the
  indexing of other, valid files submitted in the same batch.
- **FR-017**: System MUST verify an uploaded file's actual content against its
  claimed type before treating it as that type, and MUST reject a file whose
  content does not match (e.g., a renamed file) as a per-file failure rather
  than attempting to parse it as the wrong format.
- **FR-018**: System MUST exclude any page, sheet, or section from which no
  usable text could be extracted (e.g., a scanned image with no text layer)
  from the indexed content, while still reporting that it contributed no
  content, rather than silently indexing it as blank text.
- **FR-019**: System MUST report a document that produces no extractable
  content at all as indexed with no usable content — distinct from both a
  successful index and a rejected/failed file — and MUST NOT let this outcome
  block other files in the same batch from indexing normally.
- **FR-020**: System MUST distinguish, when answering a question, between "no
  documents have been indexed yet for this session" and "documents are
  indexed but none are relevant to this question," and MUST respond to each
  case with a distinct, clear message rather than treating the first case as a
  failed relevance search.
- **FR-021**: System MUST, when a question is relevant to content from
  multiple different source documents, include qualifying content and
  citations from all of those documents in a single answer rather than
  surfacing only one source.
- **FR-022**: System MUST temporarily disable question answering for a
  session while that same session's indexing is in progress, and MUST
  re-enable it automatically once indexing completes.
- **FR-023**: System MUST report a clear, explicit error to the user when the
  active model is unavailable or fails while generating an answer, rather
  than returning a silent failure or a fabricated answer.
- **FR-024**: System MUST handle a session reset requested while an answer is
  still being generated for that session by either letting the in-flight
  answer complete or abandoning it and completing the reset cleanly, and MUST
  NOT leave the session in an inconsistent partial state either way.

### Key Entities *(include if feature involves data)*

- **Document**: A single uploaded file; represented by its file name, format,
  upload time, owning session, and current indexing status (pending,
  indexed, or failed with a reason).
- **Chunk**: A retrievable unit of text derived from a document; carries its
  text content, a deterministic identifier, a reference back to its source
  document, and its precise location (page, sheet, or section).
- **Session**: An isolation boundary for one user's work; owns a set of
  indexed documents and chunks, and can be reset independently of any other
  session.
- **Query & Answer**: A single question-answer exchange; represented by the
  question text, the qualifying chunks used to answer it, the generated
  answer text, the resulting citations, and relevance scores of the chunks
  considered.
- **Model Configuration**: The active and fallback language/embedding model
  selection; represented by a model identifier, its provider, a pinned
  version/tag, and which role (active vs. fallback) it currently holds.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can upload a mixed batch of typical-sized office
  documents (PDF, Word, Excel, text) and receive indexing confirmation for
  every file within a few seconds per document.
- **SC-002**: At least 95% of answers that draw on indexed content include a
  citation that correctly identifies the exact source file and page/sheet
  used to produce that part of the answer.
- **SC-003**: In 100% of tested cases where no indexed content supports a
  question, the system clearly communicates that it could not find an answer
  rather than producing an unsupported or fabricated one.
- **SC-004**: Across all tested concurrent-session scenarios, no session ever
  sees another session's documents, answers, or citations.
- **SC-005**: An operator can switch the active AI model and verify the
  system is answering with the newly selected model in under 5 minutes,
  without any code change.
- **SC-006**: Re-uploading an already-indexed, unchanged document never
  results in duplicate entries or a measurable drop in answer quality.
- **SC-007**: When a question's answer draws on more than one source
  document, the returned citations correctly reference every contributing
  document, not just one, in all tested multi-source scenarios.
- **SC-008**: Every attempt to get an answer while the active model is
  unavailable results in a clear, visible error message, with no silent
  failures and no fabricated answers, across all tested failure scenarios.

## Assumptions

- A separate calling application (for example, a web UI, an internal tool, or
  a future API service) is responsible for presenting a user interface and
  for identifying/authenticating sessions; this backend consumes a
  session identifier but does not implement authentication itself.
- Self-hosted/local AI models are the default operating mode, with a hosted
  model provider supported as a configurable fallback — both reachable
  through the same single interface described in FR-013.
- "Typical-sized" documents means ordinary business/office documents (on the
  order of tens of pages or a few thousand spreadsheet rows), not
  multi-gigabyte files; handling of extreme file sizes is out of scope for
  this specification's success criteria.
- Indexed data for a session persists until that session is explicitly reset
  (FR-012) or an operator-defined retention/cleanup policy removes it;
  defining that retention policy's exact schedule is an operational detail
  left to deployment configuration, not this specification.
- Relevance-threshold values, chunk size, and similar tuning parameters are
  configurable operational settings rather than fixed values baked into the
  specification.
