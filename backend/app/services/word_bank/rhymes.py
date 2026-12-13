"""``POST /api/word-bank/rhymes``: rank bank words against one anchor. Pure.

Each candidate gets the directed score rhyme-suggest would give it for the anchor
(app/services/word_bank/phonetic.py). Below ``min_score`` is dropped; the rest sort by score
desc, match_depth desc, lower(text) asc (then id), and ``limit`` is applied last.

``rank_prefix`` is the ``match="prefix"`` view ("Shares a prefix with"): the front scorer (sound)
or shared leading letters (spelling) instead of the rhyme score, same exclusions and order.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.services.phonetics.front import front_score, spelling_letters, spelling_match, spelling_prefix
from app.services.phonetics.prefix import PrefixQuery, SoundPrefix, SpellingPrefix
from app.services.phonetics.types import Unit
from app.services.word_bank.phonetic import PairScorer, PhoneticWord


@dataclass(frozen=True, slots=True)
class RhymeMatch:
    word: PhoneticWord
    score: float
    match_depth: int
    prefix_letters: int | None = None  # spelling prefix only


def rank_rhymes(
    anchor: Unit,
    candidates: Sequence[PhoneticWord],
    scorer: PairScorer,
    *,
    min_score: float,
    limit: int,
    exclude_id: str | None = None,
    exclude_text: str | None = None,
) -> list[RhymeMatch]:
    """Matches for ``anchor`` among ``candidates``, skipping the word ``exclude_id``, any word equal
    to ``exclude_text`` ignoring case, and words with no pronunciation."""
    if limit < 1:
        raise ValueError(f"limit must be positive, got {limit}")
    excluded_text = exclude_text.lower() if exclude_text is not None else None
    matches: list[RhymeMatch] = []
    for word in candidates:
        if word.unit is None or word.id == exclude_id or word.sort_key == excluded_text:
            continue
        result = scorer.directed(anchor, word.unit)
        if result.score < min_score:
            continue
        matches.append(RhymeMatch(word=word, score=result.score, match_depth=result.match_depth))
    matches.sort(key=lambda m: (-m.score, -m.match_depth, m.word.sort_key, m.word.id))
    return matches[:limit]


def _prefix_match(anchor_text: str, anchor: Unit | None, word: PhoneticWord, query: PrefixQuery) -> RhymeMatch | None:
    match query:
        case SoundPrefix(min_score=min_score, k=k):
            if anchor is None or word.unit is None:
                return None
            result = front_score(
                anchor.effective_pronunciation, word.unit.effective_pronunciation, k or max(1, min(4, anchor.syllable_count))
            )
            if result.score <= 0.0 or result.score < min_score:
                return None
            return RhymeMatch(word=word, score=result.score, match_depth=result.match_depth)
        case SpellingPrefix(min_letters=min_letters):
            if not spelling_match(anchor_text, word.text, min_letters):
                return None
            a, b = spelling_letters(anchor_text), spelling_letters(word.text)
            shared = spelling_prefix(a, b)
            return RhymeMatch(word=word, score=shared / min(len(a), len(b)), match_depth=0, prefix_letters=shared)
    raise AssertionError(query)


def rank_prefix(
    anchor_text: str,
    anchor: Unit | None,
    candidates: Sequence[PhoneticWord],
    query: PrefixQuery,
    *,
    limit: int,
    exclude_id: str | None = None,
    exclude_text: str | None = None,
) -> list[RhymeMatch]:
    """Bank words sharing a front with the anchor: ``front_score`` at ``query.k`` (sound, needs
    pronunciations, ``min_score`` applies) or ``spelling_match`` (spelling, letters only). Skips the
    word ``exclude_id`` and any word equal to ``exclude_text`` ignoring case. Sorted by shared letters
    desc (spelling; 0 for sound), score desc, match_depth desc, lower(text), id."""
    if limit < 1:
        raise ValueError(f"limit must be positive, got {limit}")
    excluded_text = exclude_text.lower() if exclude_text is not None else None
    matches: list[RhymeMatch] = []
    for word in candidates:
        if word.id == exclude_id or word.sort_key == excluded_text:
            continue
        found = _prefix_match(anchor_text, anchor, word, query)
        if found is not None:
            matches.append(found)
    matches.sort(key=lambda m: (-(m.prefix_letters or 0), -m.score, -m.match_depth, m.word.sort_key, m.word.id))
    return matches[:limit]
