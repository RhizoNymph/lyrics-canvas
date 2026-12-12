"""Candidate sources: thin adapters that run a RhymeIndex (rhyme) or PrefixIndexes (prefix) for a set of anchors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, Sequence

from app.services.phonetics.index import RhymeIndex
from app.services.phonetics.prefix import PREFIX_SOURCE_LIMIT, PrefixIndexes, PrefixQuery, anchor_front, prefix_rank_key
from app.services.phonetics.score import RhymeScore, ScoreWeights
from app.services.phonetics.types import Unit

SourceName = Literal["notes", "dictionary"]


@dataclass(frozen=True, slots=True)
class Candidate:
    unit: Unit
    score: RhymeScore
    best_anchor_id: str
    source: SourceName
    prefix_letters: int | None = None  # spelling-prefix matches only


class CandidateSource(Protocol):
    name: SourceName

    def suggest(
        self, anchors: Sequence[Unit], k: int, min_score: float, limit: int, exclude: frozenset[str]
    ) -> list[Candidate]: ...

    def suggest_prefix(
        self, anchors: Sequence[Unit], query: PrefixQuery, limit: int, exclude: frozenset[str]
    ) -> list[Candidate]: ...


def suggest_from_index(
    index: RhymeIndex,
    name: SourceName,
    anchors: Sequence[Unit],
    k: int,
    min_score: float,
    limit: int,
    exclude: frozenset[str],
    weights: ScoreWeights | None = None,
) -> list[Candidate]:
    """Query the index once per anchor, keep the best anchor per unit, rank, cap at ``limit``."""
    best: dict[str, Candidate] = {}
    for anchor in anchors:
        base = anchor.pronunciation_override if anchor.pronunciation_override is not None else anchor.pronunciation
        for hit in index.query(base, k=k, min_score=min_score, limit=limit, exclude=exclude, weights=weights):
            current = best.get(hit.unit_id)
            if current is None or (hit.score.score, hit.score.match_depth) > (current.score.score, current.score.match_depth):
                unit = index.get(hit.unit_id)
                if unit is None:
                    continue
                best[hit.unit_id] = Candidate(unit=unit, score=hit.score, best_anchor_id=anchor.id, source=name)
    ranked = sorted(best.values(), key=lambda c: (-c.score.score, -c.score.match_depth, c.unit.id))
    return ranked[:limit]


def suggest_prefix_from_indexes(
    indexes: PrefixIndexes,
    name: SourceName,
    anchors: Sequence[Unit],
    query: PrefixQuery,
    limit: int,
    exclude: frozenset[str],
) -> list[Candidate]:
    """Like ``suggest_from_index``: query each anchor, keep each unit's best anchor (most shared
    letters, then score, then match depth; the first anchor on ties) as its score and
    ``best_anchor_id``. Never the anchors, ``exclude`` ids, or a text equal to an anchor's (ignoring
    case). Ranked by shared letters, score, match depth, id; capped at ``limit``."""
    excluded = exclude | {a.id for a in anchors}
    anchor_texts = {a.text.lower() for a in anchors}
    best: dict[str, Candidate] = {}
    for anchor in anchors:
        hits = anchor_front(indexes, anchor, query, min(limit, PREFIX_SOURCE_LIMIT), excluded)
        for unit_id, (score, shared) in hits.items():
            current = best.get(unit_id)
            if current is not None and prefix_rank_key(score, shared) <= prefix_rank_key(current.score, current.prefix_letters):
                continue
            unit = indexes.get(unit_id)
            if unit is None or unit.text.lower() in anchor_texts:
                continue
            best[unit_id] = Candidate(unit=unit, score=score, best_anchor_id=anchor.id, source=name, prefix_letters=shared)
    ranked = sorted(best.values(), key=lambda c: (-(c.prefix_letters or 0), -c.score.score, -c.score.match_depth, c.unit.id))
    return ranked[:limit]
