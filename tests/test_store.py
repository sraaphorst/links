import pytest

from links import store
from links.model import Link


@pytest.fixture
def conn():
    c = store.connect(":memory:")
    yield c
    c.close()


def test_add_and_read(conn):
    link = store.add(conn, "https://gist.github.com/x", "vorpal22", ["Gists", "gist", "gist"])
    assert link == Link("https://gist.github.com/x", "vorpal22", ("gist", "gists"))
    assert store.all_links(conn) == (link,)


def test_add_merges_keywords_and_keeps_profile(conn):
    store.add(conn, "https://a", "vorpal22", ["a"])
    merged = store.add(conn, "https://a", None, ["b"])
    assert merged == Link("https://a", "vorpal22", ("a", "b"))


def test_keyword_clash_is_an_error(conn):
    store.add(conn, "https://a", None, ["shared"])
    with pytest.raises(store.StoreError, match="already in use"):
        store.add(conn, "https://b", None, ["shared"])
    assert store.find_by_url(conn, "https://b") is None


def test_remove_cascades(conn):
    store.add(conn, "https://a", None, ["a", "aa"])
    assert store.remove(conn, "https://a")
    assert store.all_links(conn) == ()
    assert conn.execute("SELECT COUNT(*) FROM keywords").fetchone() == (0,)


def test_replace_all(conn):
    store.add(conn, "https://old", None, ["old"])
    new = (Link("https://n1", "p", ("x",)), Link("https://n2", None, ("y", "z")))
    assert store.replace_all(conn, new) == 2
    assert store.all_links(conn) == new
