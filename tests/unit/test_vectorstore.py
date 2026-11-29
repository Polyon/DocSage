import pytest

from rag_core.models import Chunk, Location
from rag_core.retrieval.vectorstore import ChromaVectorStore


def _chunk(session: str, n: int, *, location: Location | None = None) -> Chunk:
    return Chunk(
        chunk_id=f"{session}-c{n}",
        document_id=f"{session}-d1",
        session_id=session,
        file_name="report.pdf",
        text=f"text {n}",
        location=location or Location(page=n),
    )


def test_search_ranks_by_similarity_and_scores_are_between_0_and_1(tmp_path):
    store = ChromaVectorStore(tmp_path, "s1")
    store.add(
        [_chunk("s1", 1), _chunk("s1", 2)],
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
    )

    hits = store.search([1.0, 0.0, 0.0], top_k=2)

    assert [h.chunk.chunk_id for h in hits] == ["s1-c1", "s1-c2"]
    assert hits[0].relevance_score == pytest.approx(1.0)
    assert hits[1].relevance_score == pytest.approx(0.0)
    assert all(0.0 <= h.relevance_score <= 1.0 for h in hits)


def test_citation_metadata_round_trips(tmp_path):
    store = ChromaVectorStore(tmp_path, "s1")
    sheet = _chunk("s1", 1, location=Location(sheet="Q3"))
    store.add([sheet], [[1.0, 0.0]])

    [hit] = store.search([1.0, 0.0], top_k=1)

    assert hit.chunk == sheet
    assert hit.chunk.location == Location(page=None, sheet="Q3", section=None)


def test_re_adding_the_same_chunk_does_not_duplicate_it(tmp_path):
    store = ChromaVectorStore(tmp_path, "s1")
    chunk = _chunk("s1", 1)

    store.add([chunk], [[1.0, 0.0]])
    store.add([chunk], [[1.0, 0.0]])

    assert store.count() == 1


def test_search_on_an_empty_store_returns_nothing(tmp_path):
    assert ChromaVectorStore(tmp_path, "s1").search([1.0, 0.0], top_k=4) == []


def test_top_k_larger_than_the_store_is_fine(tmp_path):
    store = ChromaVectorStore(tmp_path, "s1")
    store.add([_chunk("s1", 1)], [[1.0, 0.0]])

    assert len(store.search([1.0, 0.0], top_k=10)) == 1


def test_sessions_sharing_a_directory_are_isolated(tmp_path):
    a, b = ChromaVectorStore(tmp_path, "a"), ChromaVectorStore(tmp_path, "b")
    a.add([_chunk("a", 1)], [[1.0, 0.0]])

    assert b.count() == 0
    assert b.search([1.0, 0.0], top_k=4) == []
    assert a.collection_name != b.collection_name


def test_storing_another_sessions_chunk_is_refused(tmp_path):
    store = ChromaVectorStore(tmp_path, "a")

    with pytest.raises(ValueError, match="another session"):
        store.add([_chunk("b", 1)], [[1.0, 0.0]])
    assert store.count() == 0


def test_reset_clears_only_this_session(tmp_path):
    a, b = ChromaVectorStore(tmp_path, "a"), ChromaVectorStore(tmp_path, "b")
    a.add([_chunk("a", 1)], [[1.0, 0.0]])
    b.add([_chunk("b", 1)], [[1.0, 0.0]])

    a.reset()

    assert a.count() == 0
    assert b.count() == 1


def test_data_survives_reopening_the_store(tmp_path):
    ChromaVectorStore(tmp_path, "a").add([_chunk("a", 1)], [[1.0, 0.0]])

    assert ChromaVectorStore(tmp_path, "a").count() == 1


def test_mismatched_chunk_and_embedding_counts_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="same length"):
        ChromaVectorStore(tmp_path, "a").add([_chunk("a", 1)], [])
