"""Prefix queries over the front and spelling indexes (docs/features/rhyme_map.md#prefix-indexes).

``PrefixQuery`` is the typed form of a request's ``match="prefix"`` options: ``SoundPrefix``
(front scorer, ``min_score`` and depth ``k``) or ``SpellingPrefix`` (leading letters only).
``common_front`` returns the units sharing a front with **every** anchor, with each anchor's score
(pattern slots rank them by the weakest member). ``anchor_front`` is one anchor's hits; rhyme-suggest
keeps, per unit, the best anchor (``sources.base.suggest_prefix_from_indexes``), as rhyme mode does.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.services.phonetics.dialect import DialectMap
from app.services.phonetics.front_index import FrontIndex
from app.services.phonetics.score import MAX_K, RhymeScore
from app.services.phonetics.spelling_index import SpellingIndex
from app.services.phonetics.types import Pronunciation, Unit

PREFIX_SOURCE_LIMIT = 5000  # per anchor query, as the rhyme sources' cap


@dataclass(frozen=True, slots=True)
class SoundPrefix:
    """Front scorer matches at or above ``min_score``; ``k`` None = each anchor's ``min(4, syllables)``."""

    min_score: float
    k: int | None = None


@dataclass(frozen=True, slots=True)
class SpellingPrefix:
    """At least ``min_letters`` shared leading letters, letter strings differ (``min_score`` unused)."""

    min_letters: int


PrefixQuery = SoundPrefix | SpellingPrefix


@dataclass(frozen=True, slots=True)
class PrefixIndexes:
    """A front index and a spelling index over the same units."""

    front: FrontIndex
    spelling: SpellingIndex

    @classmethod
    def build(cls, units: Iterable[Unit], dialect: DialectMap) -> PrefixIndexes:
        listed = list(units)
        front = FrontIndex(dialect)
        for unit in listed:
            front.insert(unit)
        return cls(front=front, spelling=SpellingIndex(listed))

    def __len__(self) -> int:
        return len(self.front)

    def get(self, unit_id: str) -> Unit | None:
        return self.front.get(unit_id)


@dataclass(frozen=True, slots=True)
class PrefixMatch:
    """``scores[i]`` is the unit's score against anchor ``i``; ``prefix_letters`` (spelling only)
    the fewest leading letters it shares with any anchor."""

    unit: Unit
    scores: tuple[RhymeScore, ...]
    prefix_letters: int | None

    @property
    def weakest(self) -> int:
        """Index of the anchor it matches least (the first one on ties)."""
        return min(range(len(self.scores)), key=lambda i: (self.scores[i].score, i))


def base_pronunciation(unit: Unit) -> Pronunciation:
    return unit.pronunciation_override if unit.pronunciation_override is not None else unit.pronunciation


def prefix_rank_key(score: RhymeScore, prefix_letters: int | None) -> tuple[int, float, int]:
    """Bigger is better: shared letters (spelling; 0 for sound), then score, then match depth."""
    return (prefix_letters or 0, score.score, score.match_depth)


def front_k(anchor: Unit, query: SoundPrefix) -> int:
    return query.k if query.k is not None else max(1, min(MAX_K, anchor.syllable_count))


def anchor_front(
    indexes: PrefixIndexes, anchor: Unit, query: PrefixQuery, limit: int, exclude: frozenset[str]
) -> dict[str, tuple[RhymeScore, int | None]]:
    """One anchor's hits: unit id -> (score, shared letters for spelling else None)."""
    match query:
        case SoundPrefix(min_score=min_score):
            hits = indexes.front.query(
                base_pronunciation(anchor), k=front_k(anchor, query), min_score=min_score, limit=limit, exclude=exclude
            )
            return {h.unit_id: (h.score, None) for h in hits}
        case SpellingPrefix(min_letters=min_letters):
            found = indexes.spelling.query(anchor.text, min_letters, limit=limit, exclude=exclude)
            return {h.unit_id: (RhymeScore(score=h.score, match_depth=0, alignment=()), h.shared) for h in found}
    raise AssertionError(query)


def common_front(
    indexes: PrefixIndexes,
    anchors: Sequence[Unit],
    query: PrefixQuery,
    exclude: frozenset[str] = frozenset(),
    limit: int = PREFIX_SOURCE_LIMIT,
) -> list[PrefixMatch]:
    """Units sharing a front with every anchor, by unit id. Never the anchors themselves, ids in
    ``exclude``, or units whose text equals an anchor's text (ignoring case)."""
    if not anchors:
        return []
    excluded = exclude | {a.id for a in anchors}
    anchor_texts = {a.text.lower() for a in anchors}
    per_anchor: list[dict[str, tuple[RhymeScore, int | None]]] = []
    for anchor in anchors:
        per_anchor.append(anchor_front(indexes, anchor, query, limit, excluded))
        if not per_anchor[-1]:
            return []
    common = set(per_anchor[0]).intersection(*per_anchor[1:])
    found: list[PrefixMatch] = []
    for unit_id in sorted(common):
        unit = indexes.get(unit_id)
        if unit is None or unit.text.lower() in anchor_texts:
            continue
        entries = [scores[unit_id] for scores in per_anchor]
        letters = [shared for _, shared in entries if shared is not None]
        found.append(
            PrefixMatch(
                unit=unit, scores=tuple(score for score, _ in entries), prefix_letters=min(letters) if letters else None
            )
        )
    return found
