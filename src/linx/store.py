"""SQLite persistence. All functions take an open connection; no global state."""

from __future__ import annotations

import os
import sqlite3
from itertools import groupby
from pathlib import Path
from typing import Iterable

from .model import Link, normalize_keywords

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    id         INTEGER PRIMARY KEY,
    url        TEXT NOT NULL UNIQUE,
    profile    TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS keywords (
    keyword TEXT PRIMARY KEY,
    link_id INTEGER NOT NULL REFERENCES links(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS keywords_link ON keywords(link_id);
"""


class StoreError(Exception):
    pass


def default_home() -> Path:
    return Path(os.environ.get("LINKS_HOME", Path.home() / ".links")).expanduser()


def connect(path: Path | str) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def all_links(conn: sqlite3.Connection) -> tuple[Link, ...]:
    rows = conn.execute(
        """SELECT l.url, l.profile, k.keyword
             FROM links l LEFT JOIN keywords k ON k.link_id = l.id
            ORDER BY l.url, k.keyword"""
    ).fetchall()
    return tuple(
        Link(url=url, profile=profile, keywords=normalize_keywords(r[2] for r in group if r[2]))
        for (url, profile), group in groupby(rows, key=lambda r: (r[0], r[1]))
    )


def find_by_url(conn: sqlite3.Connection, url: str) -> Link | None:
    return next((l for l in all_links(conn) if l.url == url), None)


def _owner_of(conn: sqlite3.Connection, keyword: str) -> str | None:
    row = conn.execute(
        "SELECT l.url FROM keywords k JOIN links l ON l.id = k.link_id WHERE k.keyword = ?", (keyword,)
    ).fetchone()
    return row[0] if row else None


def add(conn: sqlite3.Connection, url: str, profile: str | None, keywords: Iterable[str]) -> Link:
    """Add a link, or merge keywords (and update the profile, if given) into an existing one.

    A keyword already attached to a *different* link is an error: keywords are unique.
    """
    kws = normalize_keywords(keywords)
    if not kws:
        raise StoreError("at least one keyword is required")
    clashes = {k: owner for k in kws if (owner := _owner_of(conn, k)) not in (None, url)}
    if clashes:
        detail = ", ".join(f"'{k}' -> {u}" for k, u in sorted(clashes.items()))
        raise StoreError(f"keyword already in use: {detail}")
    with conn:
        conn.execute(
            """INSERT INTO links (url, profile) VALUES (?, ?)
               ON CONFLICT(url) DO UPDATE SET profile = COALESCE(excluded.profile, links.profile)""",
            (url, profile),
        )
        (link_id,) = conn.execute("SELECT id FROM links WHERE url = ?", (url,)).fetchone()
        conn.executemany(
            "INSERT OR IGNORE INTO keywords (keyword, link_id) VALUES (?, ?)", [(k, link_id) for k in kws]
        )
    found = find_by_url(conn, url)
    assert found is not None
    return found


def remove(conn: sqlite3.Connection, url: str) -> bool:
    with conn:
        return conn.execute("DELETE FROM links WHERE url = ?", (url,)).rowcount > 0


def replace_all(conn: sqlite3.Connection, links: Iterable[Link]) -> int:
    """Atomically replace the whole database with `links`."""
    links = tuple(links)
    with conn:
        conn.execute("DELETE FROM keywords")
        conn.execute("DELETE FROM links")
        for link in links:
            cur = conn.execute("INSERT INTO links (url, profile) VALUES (?, ?)", (link.url, link.profile))
            conn.executemany(
                "INSERT INTO keywords (keyword, link_id) VALUES (?, ?)",
                [(k, cur.lastrowid) for k in link.keywords],
            )
    return len(links)
