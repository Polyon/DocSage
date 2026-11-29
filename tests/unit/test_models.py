import pytest

from rag_core.models import (
    Citation,
    Document,
    DocumentFormat,
    DocumentResult,
    DocumentStatus,
    InvalidTransitionError,
    Location,
    QueryResult,
    QueryStatus,
)


def _pending() -> Document:
    return Document(document_id="d1", session_id="s1", file_name="a.pdf", format=DocumentFormat.PDF)


def test_pending_document_can_become_indexed():
    indexed = _pending().transition(DocumentStatus.INDEXED, chunk_count=3)

    assert indexed.status is DocumentStatus.INDEXED
    assert indexed.chunk_count == 3


def test_indexed_no_content_forces_zero_chunks_and_needs_a_reason():
    with pytest.raises(ValueError, match="reason"):
        _pending().transition(DocumentStatus.INDEXED_NO_CONTENT)

    doc = _pending().transition(
        DocumentStatus.INDEXED_NO_CONTENT, reason="No extractable text", chunk_count=5
    )
    assert doc.chunk_count == 0


@pytest.mark.parametrize("status", [DocumentStatus.REJECTED, DocumentStatus.FAILED])
def test_rejected_and_failed_need_a_reason(status):
    with pytest.raises(ValueError, match="reason"):
        _pending().transition(status)
    assert _pending().transition(status, reason="bad file").status_reason == "bad file"


def test_indexed_requires_at_least_one_chunk():
    with pytest.raises(ValueError, match="at least one chunk"):
        _pending().transition(DocumentStatus.INDEXED, chunk_count=0)


@pytest.mark.parametrize(
    "terminal", [DocumentStatus.INDEXED, DocumentStatus.REJECTED, DocumentStatus.FAILED]
)
def test_terminal_statuses_cannot_transition(terminal):
    doc = _pending().transition(terminal, reason="r", chunk_count=1)

    with pytest.raises(InvalidTransitionError):
        doc.transition(DocumentStatus.FAILED, reason="again")


def test_transition_returns_a_copy_and_leaves_the_original_untouched():
    original = _pending()
    original.transition(DocumentStatus.FAILED, reason="x")

    assert original.status is DocumentStatus.PENDING


def test_only_answered_results_may_carry_citations():
    citation = Citation("d1", "a.pdf", Location(page=1))

    assert QueryResult(QueryStatus.ANSWERED, "yes", (citation,)).citations == (citation,)
    with pytest.raises(ValueError, match="citations"):
        QueryResult(QueryStatus.NO_MATCH_FOUND, "none", (citation,))


def test_document_result_enforces_reason_and_rejects_pending():
    with pytest.raises(ValueError):
        DocumentResult("d1", "a.pdf", DocumentStatus.PENDING, None, 0)
    with pytest.raises(ValueError, match="status_reason"):
        DocumentResult("d1", "a.pdf", DocumentStatus.REJECTED, None, 0)
    assert DocumentResult("d1", "a.pdf", DocumentStatus.INDEXED, None, 2).chunk_count == 2
