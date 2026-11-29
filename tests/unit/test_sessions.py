import re
import threading

import pytest

from rag_core.sessions import SessionRegistry, collection_name_for


def test_collection_name_is_chroma_safe_and_unique_per_session():
    odd = collection_name_for("user/123 @ ünïcode " * 10)

    assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,61}[A-Za-z0-9]", odd)
    assert collection_name_for("a") != collection_name_for("b")
    assert collection_name_for("a") == collection_name_for("a")


@pytest.mark.parametrize("bad", ["", "   ", None])
def test_session_id_must_be_non_empty(bad):
    with pytest.raises(ValueError):
        SessionRegistry().get_or_create(bad)


def test_get_or_create_returns_the_same_state_per_session():
    registry = SessionRegistry()

    assert registry.get_or_create("a") is registry.get_or_create("a")
    assert registry.get_or_create("a") is not registry.get_or_create("b")


def test_registries_do_not_share_state():
    first, second = SessionRegistry(), SessionRegistry()
    first.get_or_create("a").add_document("d1")

    assert second.get("a") is None


def test_remove_affects_only_the_named_session():
    registry = SessionRegistry()
    registry.get_or_create("a")
    registry.get_or_create("b")

    registry.remove("a")

    assert registry.session_ids() == {"b"}


def test_indexing_flag_is_set_inside_the_block_and_cleared_after_an_error():
    state = SessionRegistry().get_or_create("a")
    assert not state.indexing_in_progress

    with pytest.raises(RuntimeError):
        with state.indexing():
            assert state.indexing_in_progress
            raise RuntimeError("boom")

    assert not state.indexing_in_progress


def test_overlapping_indexing_keeps_the_flag_until_the_last_one_ends():
    state = SessionRegistry().get_or_create("a")

    with state.indexing():
        with state.indexing():
            pass
        assert state.indexing_in_progress
    assert not state.indexing_in_progress


def test_clear_forgets_documents_but_not_a_running_ingest():
    state = SessionRegistry().get_or_create("a")
    state.add_document("d1")

    with state.indexing():
        state.clear()
        assert state.document_ids == frozenset()
        assert state.indexing_in_progress


def test_concurrent_get_or_create_yields_one_state():
    registry = SessionRegistry()
    seen = []

    def grab():
        seen.append(registry.get_or_create("shared"))

    threads = [threading.Thread(target=grab) for _ in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len({id(s) for s in seen}) == 1
