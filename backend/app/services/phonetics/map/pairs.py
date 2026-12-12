"""Pair graphs over candidates: which spans may share a group, and how well they match.

- **Conflict** (never in one group): the spans overlap on a line, or share their key word (a
  repeated word scores 1.0 but is not a rhyme or a prefix to write to).
- **Edge**: a non-conflicting pair scoring at least ``min_score``, with the depth to colour:
  rhyme = ``PairScorer.pair`` at ``k = min(k_a, k_b)`` (the stressed tails, at most 4), depth
  ``k``; sound = ``front_score`` at ``k = min(4, max(len a, len b))``, depth = its
  ``match_depth`` (at least 1).
- **Dominated** edges are dropped, so each match is made by the reading that shows it best:
  - a 2-word span whose ``shorter`` reading (its key word alone) matches the same partner at least
    as well and as deep adds nothing ("it's sloppy" / "copy" is "sloppy" / "copy");
  - a reading whose longer one (the 2-word span with it as ``shorter``) matches the same partner
    (or the partner's longer reading) deeper gives way to it: "top be" / "copy" (2 syllables)
    beats "be" / "copy" (1 syllable), as the contract prefers the multi-syllable reading.

``raw(i, j)`` scores any pair without the threshold (group cohesion after members drop).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from app.services.phonetics.front import front_score
from app.services.phonetics.map.types import MapCandidate, RhymeMode, SoundMode
from app.services.phonetics.pattern.pair import PairScorer
from app.services.phonetics.pattern.types import PatternSpan
from app.services.phonetics.score import MAX_K

_EPS = 1e-9


@dataclass(frozen=True, slots=True)
class PairEdge:
    score: float
    depth: int


def _key(i: int, j: int) -> tuple[int, int]:
    return (i, j) if i < j else (j, i)


class PairGraph:
    def __init__(
        self,
        cands: Sequence[MapCandidate],
        edges: dict[tuple[int, int], PairEdge],
        raw: Callable[[int, int], PairEdge],
    ) -> None:
        self.cands = tuple(cands)
        self._edges = edges
        self._raw = raw
        n = len(self.cands)
        conflicts = np.zeros((n, n), dtype=bool)
        for i, a in enumerate(self.cands):
            for j in range(i + 1, n):
                if conflicting(a, self.cands[j]):
                    conflicts[i, j] = conflicts[j, i] = True
        self.conflicts = conflicts

    def __len__(self) -> int:
        return len(self.cands)

    def edge(self, i: int, j: int) -> PairEdge | None:
        return self._edges.get(_key(i, j))

    def edges(self) -> dict[tuple[int, int], PairEdge]:
        return dict(self._edges)

    def conflict(self, i: int, j: int) -> bool:
        return bool(self.conflicts[i, j])

    def raw(self, i: int, j: int) -> float:
        return self.pair(i, j).score

    def pair(self, i: int, j: int) -> PairEdge:
        """The edge when there is one, else the unthresholded score and depth."""
        return self.edge(i, j) or self._raw(*_key(i, j))

    def similarity(self) -> np.ndarray:
        """Edge scores (0 where there is no edge), symmetric, zero diagonal."""
        n = len(self.cands)
        matrix = np.zeros((n, n), dtype=np.float64)
        for (i, j), e in self._edges.items():
            matrix[i, j] = matrix[j, i] = e.score
        return matrix


def conflicting(a: MapCandidate, b: MapCandidate) -> bool:
    return a.pos.overlaps(b.pos) or (bool(a.key) and a.key == b.key)


def _alternatives(i: int, j: int, other: Sequence[int | None]) -> list[tuple[int, int]]:
    oi, oj = other[i], other[j]
    found: list[tuple[int, int]] = []
    for a, b in ((oi, j), (i, oj), (oi, oj)):
        if a is not None and b is not None and (a, b) != (i, j):
            found.append((a, b))
    return found


def _dominated(
    i: int,
    j: int,
    edge: PairEdge,
    cands: Sequence[MapCandidate],
    longer: Sequence[int | None],
    scored: dict[tuple[int, int], PairEdge],
) -> bool:
    shorter = [c.shorter for c in cands]
    for a, b in _alternatives(i, j, shorter):
        alt = None if conflicting(cands[a], cands[b]) else scored.get(_key(a, b))
        if alt is not None and alt.score >= edge.score - _EPS and alt.depth >= edge.depth:
            return True
    for a, b in _alternatives(i, j, longer):
        alt = None if conflicting(cands[a], cands[b]) else scored.get(_key(a, b))
        if alt is not None and alt.depth > edge.depth:
            return True
    return False


def _without_dominated(
    cands: Sequence[MapCandidate], scored: dict[tuple[int, int], PairEdge]
) -> dict[tuple[int, int], PairEdge]:
    longer: list[int | None] = [None] * len(cands)
    for c in cands:
        if c.shorter is not None:
            longer[c.shorter] = c.id
    return {pair: e for pair, e in scored.items() if not _dominated(pair[0], pair[1], e, cands, longer, scored)}


def _as_span(c: MapCandidate) -> PatternSpan:
    return PatternSpan(pos=c.pos, unit=c.unit, tail=c.k)


def rhyme_graph(cands: Sequence[MapCandidate], mode: RhymeMode) -> PairGraph:
    scorer = PairScorer(mode.min_score, mode.weights)
    spans = [_as_span(c) for c in cands]
    signatures = [scorer.signature(s) for s in spans]
    scored: dict[tuple[int, int], PairEdge] = {}
    for i, a in enumerate(cands):
        for j in range(i + 1, len(cands)):
            b = cands[j]
            if conflicting(a, b):
                continue
            result = scorer.pair_signatures(signatures[i], signatures[j])
            if result is not None:
                scored[(i, j)] = PairEdge(result, min(a.k, b.k))

    def raw(i: int, j: int) -> PairEdge:
        k = min(cands[i].k, cands[j].k)
        return PairEdge(scorer.at(spans[i], spans[j], k).score, k)

    return PairGraph(cands, _without_dominated(cands, scored), raw)


def sound_graph(cands: Sequence[MapCandidate], mode: SoundMode) -> PairGraph:
    def front(i: int, j: int) -> PairEdge:
        a, b = cands[i].unit, cands[j].unit
        k = max(1, min(MAX_K, max(a.syllable_count, b.syllable_count)))
        result = front_score(a.effective_pronunciation, b.effective_pronunciation, k, mode.weights)
        return PairEdge(result.score, max(1, result.match_depth))

    # the gate needs identical first onsets: only pairs inside an onset bucket can share a front
    buckets: dict[tuple[str, ...], list[int]] = {}
    for c in cands:
        buckets.setdefault(c.unit.effective_pronunciation.syllables[0].onset, []).append(c.id)
    scored: dict[tuple[int, int], PairEdge] = {}
    for members in buckets.values():
        for x, i in enumerate(members):
            for j in members[x + 1 :]:
                if conflicting(cands[i], cands[j]):
                    continue
                edge = front(i, j)
                if edge.score >= mode.min_score:
                    scored[_key(i, j)] = edge
    return PairGraph(cands, _without_dominated(cands, scored), front)
