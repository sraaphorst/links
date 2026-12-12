"""Pure keyword resolution: query terms -> a link, a set of candidates, or suggestions."""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from functools import reduce
from typing import Callable, Iterable

from .model import Link, normalize_keyword


@dataclass(frozen=True)
class Found:
    link: Link


@dataclass(frozen=True)
class Ambiguous:
    candidates: tuple[Link, ...]


@dataclass(frozen=True)
class NotFound:
    suggestions: tuple[str, ...]


Resolution = Found | Ambiguous | NotFound

# Match tiers, strongest first. A term uses the first tier that yields anything.
_TIERS: tuple[Callable[[str, str], bool], ...] = (
    lambda kw, term: kw == term,
    lambda kw, term: kw.startswith(term),
    lambda kw, term: term in kw,
)


def matches_for_term(links: tuple[Link, ...], term: str) -> frozenset[str]:
    """URLs of the links matched by a single term, using the strongest tier that hits."""
    hits = (
        frozenset(l.url for l in links if any(tier(k, term) for k in l.keywords)) for tier in _TIERS
    )
    return next((h for h in hits if h), frozenset())


def resolve(links: Iterable[Link], terms: Iterable[str]) -> Resolution:
    """Every term must match (intersection). Exact beats prefix beats substring, per term."""
    links = tuple(links)
    terms = tuple(t for t in map(normalize_keyword, terms) if t)
    if not terms:
        return NotFound(())
    urls = reduce(frozenset.intersection, (matches_for_term(links, t) for t in terms))
    chosen = tuple(l for l in links if l.url in urls)
    match chosen:
        case (only,):
            return Found(only)
        case ():
            return NotFound(suggest(links, terms))
        case _:
            return Ambiguous(chosen)


def suggest(links: tuple[Link, ...], terms: tuple[str, ...], n: int = 5) -> tuple[str, ...]:
    vocabulary = sorted({k for l in links for k in l.keywords})
    close = (w for t in terms for w in difflib.get_close_matches(t, vocabulary, n=n, cutoff=0.6))
    return tuple(dict.fromkeys(close))[:n]


def exact(links: Iterable[Link], keyword: str) -> Link | None:
    """Exact keyword lookup, for destructive operations where fuzziness is unwelcome."""
    kw = normalize_keyword(keyword)
    return next((l for l in links if kw in l.keywords), None)
