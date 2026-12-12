"""Front index: sound-prefix lookup over the first syllable (docs/features/rhyme_map.md#prefix-indexes).

Every unit joins one bucket keyed by its first effective syllable's nucleus, then its onset. The
front gate (``front.front_score``) needs identical first onsets and first vowels at least
``FRONT_GATE_NUCLEUS`` similar, so a query walks the anchor nucleus's ``vowel_neighbours`` and,
in each, the onsets equal to the anchor's (``onset_similarity == 1.0``). Members are scored with
``front_score`` at the requested depth; members sharing their first ``k`` syllables share the
score, so each distinct front is scored once per query. Ranked by score, match depth, unit id.
"""

from __future__ import annotations

from app.services.phonetics.dialect import DialectMap
from app.services.phonetics.distance import vowel_neighbours
from app.services.phonetics.errors import RhymeIndexError, RhymeQueryError
from app.services.phonetics.front import DEFAULT_FRONT_WEIGHTS, FRONT_GATE_NUCLEUS, FrontWeights, front_score
from app.services.phonetics.index import IndexHit
from app.services.phonetics.score import MAX_K, RhymeScore, nucleus_similarity, onset_similarity
from app.services.phonetics.types import Pronunciation, PronunciationSource, Syllable, Unit, WordPronunciation

Onset = tuple[str, ...]


def _pron(syllables: tuple[Syllable, ...]) -> Pronunciation:
    return Pronunciation(words=(WordPronunciation("", syllables, PronunciationSource.override),))


class FrontIndex:
    def __init__(self, dialect: DialectMap, weights: FrontWeights = DEFAULT_FRONT_WEIGHTS) -> None:
        self._dialect = dialect
        self._digest = dialect.digest()
        self._weights = weights
        self._units: dict[str, Unit] = {}
        # first nucleus -> first onset -> unit ids
        self._buckets: dict[str, dict[Onset, set[str]]] = {}

    @property
    def dialect(self) -> DialectMap:
        return self._dialect

    def __len__(self) -> int:
        return len(self._units)

    def __contains__(self, unit_id: str) -> bool:
        return unit_id in self._units

    def get(self, unit_id: str) -> Unit | None:
        return self._units.get(unit_id)

    def insert(self, unit: Unit) -> None:
        if unit.dialect_digest != self._digest:
            raise RhymeIndexError(f"unit {unit.id!r} was built with dialect {unit.dialect_digest[:8]}, index uses {self._digest[:8]}")
        syllables = unit.effective_pronunciation.syllables
        if not syllables:
            raise RhymeIndexError(f"unit {unit.id!r} has no syllables")
        if unit.id in self._units:
            self.remove(unit.id)
        self._units[unit.id] = unit
        first = syllables[0]
        self._buckets.setdefault(first.nucleus, {}).setdefault(first.onset, set()).add(unit.id)

    def remove(self, unit_id: str) -> None:
        unit = self._units.pop(unit_id, None)
        if unit is None:
            return
        first = unit.effective_pronunciation.syllables[0]
        onsets = self._buckets.get(first.nucleus)
        if onsets is None:
            return
        ids = onsets.get(first.onset)
        if ids is None:
            return
        ids.discard(unit_id)
        if not ids:
            del onsets[first.onset]
            if not onsets:
                del self._buckets[first.nucleus]

    def _candidates(self, first: Syllable) -> list[str]:
        """Unit ids whose first syllable passes the front gate against ``first``."""
        found: list[str] = []
        for nucleus in vowel_neighbours(first.nucleus):
            onsets = self._buckets.get(nucleus)
            if onsets is None:
                continue
            probe = Syllable(onset=(), nucleus=nucleus, coda=(), stress=0)
            if nucleus_similarity(first, probe) < FRONT_GATE_NUCLEUS:
                continue
            for onset, ids in onsets.items():
                if onset == first.onset or onset_similarity(first, Syllable(onset, nucleus, (), 0)) == 1.0:
                    found.extend(ids)
        return found

    def query(
        self,
        pron: Pronunciation,
        k: int,
        min_score: float,
        limit: int,
        exclude: frozenset[str] = frozenset(),
        weights: FrontWeights | None = None,
    ) -> list[IndexHit]:
        """Units sharing a front with ``pron`` (dialect applied here): ``front_score >= min_score``
        and above 0, best first. The anchor itself is not excluded unless its id is in ``exclude``."""
        if not 1 <= k <= MAX_K:
            raise RhymeQueryError(f"k must be in 1..{MAX_K}, got {k}")
        if limit < 1:
            raise RhymeQueryError(f"limit must be positive, got {limit}")
        if not 0.0 <= min_score <= 1.0:
            raise RhymeQueryError(f"min_score must be in [0, 1], got {min_score}")
        weights = weights or self._weights
        effective = self._dialect.apply(pron)
        syllables = effective.syllables
        if not syllables:
            return []
        memo: dict[tuple[Syllable, ...], RhymeScore] = {}
        scored: list[tuple[float, int, str, RhymeScore]] = []
        for uid in self._candidates(syllables[0]):
            if uid in exclude:
                continue
            front = self._units[uid].effective_pronunciation.syllables[:k]
            result = memo.get(front)
            if result is None:
                result = front_score(effective, _pron(front), k, weights)
                memo[front] = result
            if result.score <= 0.0 or result.score < min_score:
                continue
            scored.append((-result.score, -result.match_depth, uid, result))
        scored.sort(key=lambda item: (item[0], item[1], item[2]))
        return [IndexHit(unit_id=uid, score=result) for _, _, uid, result in scored[:limit]]
