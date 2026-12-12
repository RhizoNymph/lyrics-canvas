"""Ranked word sets for the next line(s): one pick per pattern slot (docs/features/rhyme_map.md#ranked-sets).

Pure. Input: each slot's column in its final order (after ``order``, before paging), as
``SetOption`` values wrapping whatever the caller shows (the column's candidate models). A beam
search goes slot by slot over each column's first ``SET_TOP`` options, keeping the best ``SET_BEAM``
partial sets by the requested order's key, and never lets a set repeat a word (same text
case-insensitively, or same last word).

    score = (0.6 * weakest + 0.4 * mean) * (0.85 + 0.15 * fits / len(picks))

Order ``rhyme``: score desc, weakest desc, pick ids. Order ``meaning``: band of weakest (perfect
first), mean similarity desc, score desc, then the rhyme keys.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from app.services.phonetics.front import spelling_letters
from app.services.rhyme_order import BAND_RANK, Band, OrderName, band_of, wire_similarity

SET_TOP = 12  # options per slot column the search looks at
SET_BEAM = 200  # partial sets kept after each slot
SET_DECIMALS = 4

WEAKEST_WEIGHT = 0.6
MEAN_WEIGHT = 0.4
FIT_BASE = 0.85
FIT_BONUS = 0.15

T = TypeVar("T")


class SetSearchError(ValueError):
    """A set search parameter is out of range (limit, top or beam below 1)."""


@dataclass(frozen=True, slots=True)
class SetOption(Generic[T]):
    """One candidate of a slot column. ``similarity`` is set only when meaning order was applied."""

    item: T
    id: str
    text: str
    score: float
    fits: bool
    similarity: float | None


@dataclass(frozen=True, slots=True)
class RankedSet(Generic[T]):
    picks: tuple[SetOption[T], ...]  # one per slot, slot order
    score: float  # set_score, rounded to 4 decimals
    weakest: float  # min pick score
    mean: float  # mean pick score, rounded to 4 decimals
    fits: int  # picks that fit their slot
    band: Band  # band_of(weakest)
    similarity: float | None  # mean pick similarity (4 decimals) in meaning order, else None


def last_word(text: str) -> str:
    """The text's last word, lowercased letters only ("Steady!" -> "steady"); the lowercased token
    when it has no letters ("42")."""
    tokens = text.split()
    if not tokens:
        return ""
    token = tokens[-1]
    return spelling_letters(token) or token.lower()


def _text_key(text: str) -> str:
    return " ".join(text.lower().split())


def set_score(scores: Sequence[float], fits: int) -> float:
    """``(0.6 * weakest + 0.4 * mean) * (0.85 + 0.15 * fits / len(scores))``, unrounded."""
    if not scores:
        raise SetSearchError("a set needs at least one pick")
    weakest = min(scores)
    mean = sum(scores) / len(scores)
    return (WEAKEST_WEIGHT * weakest + MEAN_WEIGHT * mean) * (FIT_BASE + FIT_BONUS * fits / len(scores))


def _build(picks: tuple[SetOption[T], ...], order: OrderName) -> RankedSet[T]:
    scores = [p.score for p in picks]
    fits = sum(1 for p in picks if p.fits)
    weakest = min(scores)
    similarity: float | None = None
    if order == "meaning":
        sims = [p.similarity for p in picks if p.similarity is not None]
        similarity = wire_similarity(sum(sims) / len(sims)) if sims else None
    return RankedSet(
        picks=picks,
        score=round(set_score(scores, fits), SET_DECIMALS),
        weakest=weakest,
        mean=round(sum(scores) / len(scores), SET_DECIMALS),
        fits=fits,
        band=band_of(weakest),
        similarity=similarity,
    )


def _rhyme_key(s: RankedSet[T]) -> tuple[float, float, tuple[str, ...]]:
    return (-s.score, -s.weakest, tuple(p.id for p in s.picks))


def _meaning_key(s: RankedSet[T]) -> tuple[int, float, float, float, tuple[str, ...]]:
    similarity = -s.similarity if s.similarity is not None else math.inf
    return (BAND_RANK[s.band], similarity, -s.score, -s.weakest, tuple(p.id for p in s.picks))


def _sort_key(order: OrderName) -> Callable[[RankedSet[T]], tuple]:
    match order:
        case "rhyme":
            return _rhyme_key
        case "meaning":
            return _meaning_key


@dataclass(frozen=True, slots=True)
class _Partial(Generic[T]):
    ranked: RankedSet[T]
    texts: frozenset[str]
    words: frozenset[str]


def _extend(partial: _Partial[T] | None, option: SetOption[T], order: OrderName) -> _Partial[T] | None:
    text, word = _text_key(option.text), last_word(option.text)
    if partial is None:
        return _Partial(_build((option,), order), frozenset({text}), frozenset({word}))
    if text in partial.texts or word in partial.words:
        return None
    return _Partial(_build((*partial.ranked.picks, option), order), partial.texts | {text}, partial.words | {word})


def ranked_sets(
    columns: Sequence[Sequence[SetOption[T]]],
    order: OrderName,
    limit: int,
    *,
    top: int = SET_TOP,
    beam: int = SET_BEAM,
) -> list[RankedSet[T]]:
    """The best ``limit`` sets with one pick from each column's first ``top`` options, in ``order``.

    Empty when there are no columns, a column is empty, or every combination repeats a word.
    ``order`` is the order actually applied to the columns (``"rhyme"`` after a meaning fallback).
    """
    if limit < 1 or top < 1 or beam < 1:
        raise SetSearchError(f"limit, top and beam must be >= 1, got {limit}, {top}, {beam}")
    if not columns or any(not column for column in columns):
        return []
    key = _sort_key(order)
    partials: list[_Partial[T] | None] = [None]
    for column in columns:
        grown = [
            extended
            for partial in partials
            for option in column[:top]
            if (extended := _extend(partial, option, order)) is not None
        ]
        if not grown:
            return []
        grown.sort(key=lambda p: key(p.ranked))
        partials = list(grown[:beam])
    finished = [p.ranked for p in partials if p is not None]
    return finished[:limit]
