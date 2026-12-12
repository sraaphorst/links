"""Core immutable data types and JSON (de)serialization."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterable, Mapping

DUMP_VERSION = 1


@dataclass(frozen=True)
class Link:
    url: str
    profile: str | None
    keywords: tuple[str, ...]

    def with_keywords(self, extra: Iterable[str]) -> Link:
        return replace(self, keywords=normalize_keywords((*self.keywords, *extra)))


def normalize_keyword(word: str) -> str:
    return word.strip().lower()


def normalize_keywords(words: Iterable[str]) -> tuple[str, ...]:
    """Lower-case, strip, drop empties, de-duplicate, sort."""
    return tuple(sorted({k for k in map(normalize_keyword, words) if k}))


def link_to_json(link: Link) -> dict[str, Any]:
    return {"url": link.url, "profile": link.profile, "keywords": list(link.keywords)}


def link_from_json(obj: Mapping[str, Any]) -> Link:
    url = obj.get("url")
    if not isinstance(url, str) or not url:
        raise ValueError(f"link entry is missing a url: {obj!r}")
    profile = obj.get("profile")
    if profile is not None and not isinstance(profile, str):
        raise ValueError(f"profile must be a string or null: {obj!r}")
    return Link(url=url, profile=profile or None, keywords=normalize_keywords(obj.get("keywords", ())))


def dump_to_json(links: Iterable[Link]) -> dict[str, Any]:
    return {"version": DUMP_VERSION, "links": [link_to_json(l) for l in links]}


def dump_from_json(obj: Mapping[str, Any]) -> tuple[Link, ...]:
    if obj.get("version") != DUMP_VERSION:
        raise ValueError(f"unsupported dump version: {obj.get('version')!r}")
    links = tuple(link_from_json(o) for o in obj.get("links", ()))
    _check_unique(links)
    return links


def _check_unique(links: tuple[Link, ...]) -> None:
    urls = [l.url for l in links]
    dup_urls = {u for u in urls if urls.count(u) > 1}
    if dup_urls:
        raise ValueError(f"duplicate urls in dump: {sorted(dup_urls)}")
    kws = [k for l in links for k in l.keywords]
    dup_kws = {k for k in kws if kws.count(k) > 1}
    if dup_kws:
        raise ValueError(f"keywords used by more than one link: {sorted(dup_kws)}")
