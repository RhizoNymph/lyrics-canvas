"""Prefix matching: the front (sound prefix) scorer and the spelling prefix helpers.

The front scorer mirrors ``score.score`` but aligns syllables left to right from the first one
(docs/features/rhyme_map.md#front-scorer). Two words "share a front" when their first syllables
have the same onset and close vowels; deeper syllables add onset, vowel and coda agreement with
the same depth weights as the rhyme scorer. Spelling prefixes compare leading letters only.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.phonetics.errors import RhymeQueryError
from app.services.phonetics.score import (
    DELETABLE_COST,
    DEPTH_WEIGHTS,
    MATCH_DEPTH_THRESHOLD,
    MAX_K,
    ZERO_SCORE,
    RhymeScore,
    SyllableAlignment,
    _paired_cost,
    nucleus_similarity,
    onset_similarity,
)
from app.services.phonetics.types import Pronunciation, Syllable

# the first syllables' vowels must be at least this similar, or the pair has no common front
FRONT_GATE_NUCLEUS = 0.8


@dataclass(frozen=True, slots=True)
class FrontWeights:
    onset: float = 1.0
    vowel: float = 1.0
    coda: float = 0.5

    def __post_init__(self) -> None:
        # the deepest aligned syllable drops its coda, so onset + vowel must carry weight on their own
        if min(self.onset, self.vowel, self.coda) < 0 or self.onset + self.vowel <= 0:
            raise RhymeQueryError("front weights must be non-negative with onset + vowel > 0")


DEFAULT_FRONT_WEIGHTS = FrontWeights()


def coda_similarity_left(a: Syllable, b: Syllable) -> float:
    """Left-aligned coda pairing; the best over dropping dialect-deletable final phones."""
    if a.coda == b.coda:
        return 1.0
    denom = max(len(a.coda), len(b.coda), 1)
    best = 0.0
    for drop_a in range(a.deletable_coda + 1):
        ca = a.coda[: len(a.coda) - drop_a] if drop_a else a.coda
        for drop_b in range(b.deletable_coda + 1):
            cb = b.coda[: len(b.coda) - drop_b] if drop_b else b.coda
            cost = DELETABLE_COST * (drop_a + drop_b) + _paired_cost(ca, cb, right_aligned=False)
            best = max(best, 1.0 - cost / denom)
    return max(0.0, min(1.0, best))


def _align_front(
    a: Syllable, b: Syllable, weights: FrontWeights, *, include_coda: bool
) -> tuple[float, float, float, float]:
    nuc = nucleus_similarity(a, b)
    ons = onset_similarity(a, b)
    cod = coda_similarity_left(a, b)
    if include_coda:
        total = (weights.onset * ons + weights.vowel * nuc + weights.coda * cod) / (
            weights.onset + weights.vowel + weights.coda
        )
    else:
        total = (weights.onset * ons + weights.vowel * nuc) / (weights.onset + weights.vowel)
    if nuc == 1.0 and ons == 1.0 and (cod == 1.0 or not include_coda):
        total = 1.0
    return nuc, cod, ons, total


def front_score(
    a: Pronunciation, b: Pronunciation, k: int, weights: FrontWeights = DEFAULT_FRONT_WEIGHTS
) -> RhymeScore:
    """Score how much two pronunciations share a front over their first ``k`` syllables.

    Depth ``d = min(k, len(a), len(b))``; syllables align left to right (index ``i`` on both
    sides). The coda of the deepest aligned syllable is not part of the front
    (con-fi-DANTS / con-fi-DENCE agree through "d + vowel"). Gate: the first syllables need
    identical onsets (two empty onsets match) and a vowel similarity of at least 0.8, else the
    score is ``ZERO_SCORE``. The depth-weighted mean runs over ``min(k, max(len(a), len(b)))``
    syllables like ``score.score``; identical leading syllables at that depth score exactly 1.0.
    ``match_depth`` counts leading aligned syllables whose total is >= 0.8.
    """
    if not 1 <= k <= MAX_K:
        raise RhymeQueryError(f"k must be in 1..{MAX_K}, got {k}")
    sa = a.syllables
    sb = b.syllables
    d = min(k, len(sa), len(sb))
    if d == 0:
        return ZERO_SCORE
    if onset_similarity(sa[0], sb[0]) < 1.0 or nucleus_similarity(sa[0], sb[0]) < FRONT_GATE_NUCLEUS:
        return ZERO_SCORE
    padded_depth = min(k, max(len(sa), len(sb)))
    weight_sum = sum(DEPTH_WEIGHTS[:padded_depth])
    alignment: list[SyllableAlignment] = []
    weighted = 0.0
    for i in range(d):
        nuc, cod, ons, total = _align_front(sa[i], sb[i], weights, include_coda=i < d - 1)
        alignment.append(SyllableAlignment(a_index=i, b_index=i, nucleus=nuc, coda=cod, onset=ons, total=total))
        weighted += DEPTH_WEIGHTS[i] * total
    match_depth = 0
    for entry in alignment:
        if entry.total < MATCH_DEPTH_THRESHOLD:
            break
        match_depth += 1
    value = 1.0 if d == padded_depth and all(e.total == 1.0 for e in alignment) else weighted / weight_sum
    return RhymeScore(score=max(0.0, min(1.0, value)), match_depth=match_depth, alignment=tuple(alignment))


def spelling_letters(text: str) -> str:
    """Lowercased letters only (any Unicode letter); apostrophes, hyphens, spaces, digits dropped."""
    return "".join(ch for ch in text.lower() if ch.isalpha())


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def spelling_prefix(a: str, b: str) -> int:
    """Length of the common leading run of ``spelling_letters(a)`` and ``spelling_letters(b)``."""
    return _common_prefix(spelling_letters(a), spelling_letters(b))


def spelling_score(a: str, b: str) -> float:
    """Shared leading letters over the shorter letter string; 0 when either has no letters."""
    la = spelling_letters(a)
    lb = spelling_letters(b)
    if not la or not lb:
        return 0.0
    return _common_prefix(la, lb) / min(len(la), len(lb))


def spelling_match(a: str, b: str, min_prefix_letters: int) -> bool:
    """A spelling-prefix match: at least ``min_prefix_letters`` shared and the letter strings differ."""
    la = spelling_letters(a)
    lb = spelling_letters(b)
    return la != lb and _common_prefix(la, lb) >= min_prefix_letters
