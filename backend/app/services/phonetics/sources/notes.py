"""Notes source: per-request rhyme and prefix indexes over the requesting user's snippet line units.

The indexes are built on first use, so a rhyme request never builds the prefix indexes and a
prefix request never builds the rhyme index. A source lives for one request and is read from one
worker thread.
"""

from __future__ import annotations

from typing import Iterable, Sequence

from app.services.phonetics.dialect import DialectMap
from app.services.phonetics.index import RhymeIndex
from app.services.phonetics.prefix import PrefixIndexes, PrefixQuery
from app.services.phonetics.score import ScoreWeights
from app.services.phonetics.sources.base import Candidate, SourceName, suggest_from_index, suggest_prefix_from_indexes
from app.services.phonetics.types import Unit


class NotesSource:
    name: SourceName = "notes"

    def __init__(self, units: Iterable[Unit], dialect: DialectMap, weights: ScoreWeights | None = None) -> None:
        self._units: dict[str, Unit] = {u.id: u for u in units}
        self._dialect = dialect
        self._weights = weights
        self._index: RhymeIndex | None = None
        self._prefix: PrefixIndexes | None = None

    def __len__(self) -> int:
        return len(self._units)

    @property
    def index(self) -> RhymeIndex:
        if self._index is None:
            index = RhymeIndex(self._dialect)
            for unit in self._units.values():
                index.insert(unit)
            self._index = index
        return self._index

    @property
    def prefix_indexes(self) -> PrefixIndexes:
        if self._prefix is None:
            self._prefix = PrefixIndexes.build(self._units.values(), self._dialect)
        return self._prefix

    def suggest(
        self, anchors: Sequence[Unit], k: int, min_score: float, limit: int, exclude: frozenset[str]
    ) -> list[Candidate]:
        return suggest_from_index(self.index, self.name, anchors, k, min_score, limit, exclude, self._weights)

    def suggest_prefix(
        self, anchors: Sequence[Unit], query: PrefixQuery, limit: int, exclude: frozenset[str]
    ) -> list[Candidate]:
        return suggest_prefix_from_indexes(self.prefix_indexes, self.name, anchors, query, limit, exclude)
