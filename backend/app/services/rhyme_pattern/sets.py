"""Ranked word sets for the next line(s): one pick per pattern slot (docs/features/rhyme_map.md#ranked-sets).

Pure. Input: each slot's column in its final order (after ``order``, before paging), as
``SetOption`` values wrapping whatever the caller shows (the column's candidate models).

1. Homophones collapse per column: of options with the same full pronunciation (``sound``), only
   the first in column order stays; the search uses the first ``SET_TOP`` distinct ones.
2. A beam search goes slot by slot, keeping the best ``SET_BEAM`` partial sets by the requested
   order's key, and never lets a set repeat a word (same text case-insensitively, or same last word).
3. Greedy diverse selection over the ranked sets: a set is skipped while one of its picks (lowercased
   text) is already in ``MAX_PICK_REUSE`` selected sets; when the walk ends short of the limit, the
   skipped sets fill in, in rank order, after the selected ones.

    score = (0.6 * weakest + 0.4 * mean) * (0.85 + 0.15 * fits / len(picks))

Order ``rhyme``: score desc, weakest desc, pick ids. Order ``meaning``: band of weakest (perfect
first), mean similarity desc, score desc, then the rhyme keys.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Hashable, Iterable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from app.services.phonetics.front import spelling_letters
from app.services.rhyme_order import BAND_RANK, Band, OrderName, band_of, wire_similarity

SET_TOP = 12  # options per slot column the search looks at
SET_BEAM = 200  # partial sets kept after each slot
MAX_PICK_REUSE = 2  # selected sets a pick (lowercased text) may appear in before a set using it is skipped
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
    """One candidate of a slot column. ``similarity`` is set only when meaning order was applied.
    ``sound`` is the full pronunciation (equal sounds are homophones); None never collapses."""

    item: T
    id: str
    text: str
    score: float
    fits: bool
    similarity: float | None
    sound: Hashable | None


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


def distinct_sounds(column: Iterable[SetOption[T]], top: int = SET_TOP) -> list[SetOption[T]]:
    """The first ``top`` options of ``column`` with distinct sounds (first in column order wins).
    Reads ``column`` only as far as needed."""
    seen: set[Hashable] = set()
    kept: list[SetOption[T]] = []
    if top < 1:
        return kept
    for option in column:
        if option.sound is not None:
            if option.sound in seen:
                continue
            seen.add(option.sound)
        kept.append(option)
        if len(kept) >= top:
            break
    return kept


def beam_sets(
    columns: Sequence[Sequence[SetOption[T]]], order: OrderName, *, beam: int = SET_BEAM
) -> list[RankedSet[T]]:
    """Every complete set the beam keeps (at most ``beam``), best first in ``order``.

    Each column is used whole; empty when a column is empty or every combination repeats a word."""
    if beam < 1:
        raise SetSearchError(f"beam must be >= 1, got {beam}")
    if not columns or any(not column for column in columns):
        return []
    key = _sort_key(order)
    partials: list[_Partial[T] | None] = [None]
    for column in columns:
        grown = [
            extended
            for partial in partials
            for option in column
            if (extended := _extend(partial, option, order)) is not None
        ]
        if not grown:
            return []
        grown.sort(key=lambda p: key(p.ranked))
        partials = list(grown[:beam])
    return [p.ranked for p in partials if p is not None]


def select_diverse(ranked: Sequence[RankedSet[T]], limit: int, max_reuse: int = MAX_PICK_REUSE) -> list[RankedSet[T]]:
    """Walk ``ranked`` in order, skipping a set while one of its picks (lowercased text) is already in
    ``max_reuse`` selected sets, until ``limit``; then fill from the skipped sets in rank order."""
    if limit < 1 or max_reuse < 1:
        raise SetSearchError(f"limit and max_reuse must be >= 1, got {limit}, {max_reuse}")
    uses: dict[str, int] = {}
    selected: list[RankedSet[T]] = []
    skipped: list[RankedSet[T]] = []
    for candidate in ranked:
        if len(selected) >= limit:
            break
        texts = [_text_key(p.text) for p in candidate.picks]
        if any(uses.get(t, 0) >= max_reuse for t in texts):
            skipped.append(candidate)
            continue
        selected.append(candidate)
        for t in texts:
            uses[t] = uses.get(t, 0) + 1
    return selected + skipped[: limit - len(selected)]


def ranked_sets(
    columns: Sequence[Iterable[SetOption[T]]],
    order: OrderName,
    limit: int,
    *,
    top: int = SET_TOP,
    beam: int = SET_BEAM,
    max_reuse: int = MAX_PICK_REUSE,
) -> list[RankedSet[T]]:
    """Up to ``limit`` diverse sets with one pick from each column's first ``top`` distinct-sound
    options, in ``order`` (the order actually applied: ``"rhyme"`` after a meaning fallback).

    Empty when there are no columns, a column is empty, or every combination repeats a word.
    """
    if limit < 1 or top < 1 or beam < 1 or max_reuse < 1:
        raise SetSearchError(f"limit, top, beam and max_reuse must be >= 1, got {limit}, {top}, {beam}, {max_reuse}")
    pools = [distinct_sounds(column, top) for column in columns]
    return select_diverse(beam_sets(pools, order, beam=beam), limit, max_reuse)
