"""Prefix indexes over the CMU dictionary: built beside the rhyme index, brute-force checked, timed."""

from __future__ import annotations

import logging
import time

import pytest

from app.services.phonetics import DEFAULT_DIALECT_MAP, pronounce
from app.services.phonetics.front import front_score, spelling_match
from app.services.phonetics.prefix import SoundPrefix, SpellingPrefix
from app.services.phonetics.sources.dictionary import DictionarySource
from app.services.phonetics.units import unit_from_text

logger = logging.getLogger(__name__)

BUDGET_MS = 200.0


@pytest.fixture(scope="module")
def dictionary() -> DictionarySource:
    src = DictionarySource()
    src.indexes(include_rare=False)  # warm
    return src


def test_prefix_indexes_share_the_rhyme_index_cache_entry(dictionary: DictionarySource):
    first = dictionary.indexes(include_rare=False)
    again = DictionarySource().indexes(include_rare=False)
    assert again is first
    assert dictionary.index() is first.rhyme
    assert dictionary.prefix_indexes() is first.prefix
    assert len(first.prefix) == len(first.rhyme)
    assert len(first.prefix.spelling) == len(first.rhyme)


@pytest.mark.parametrize("word,k", [("confidence", 2), ("confidence", 3), ("butter", 2), ("other", 1), ("station", 2)])
def test_front_query_equals_brute_force_over_the_dictionary(dictionary: DictionarySource, word: str, k: int):
    prefix = dictionary.prefix_indexes()
    anchor = DEFAULT_DIALECT_MAP.apply(pronounce(word))
    expected = []
    for unit in dictionary.index().units():
        result = front_score(anchor, unit.effective_pronunciation, k)
        if result.score > 0 and result.score >= 0.75:
            expected.append((unit.id, result.score))
    expected.sort(key=lambda item: item[0])
    hits = prefix.front.query(pronounce(word), k=k, min_score=0.75, limit=100_000)
    assert sorted((h.unit_id, h.score.score) for h in hits) == expected


@pytest.mark.parametrize("word,letters", [("confidence", 3), ("confidence", 6), ("rain", 4)])
def test_spelling_query_equals_brute_force_over_the_dictionary(dictionary: DictionarySource, word: str, letters: int):
    expected = sorted(u.id for u in dictionary.index().units() if spelling_match(word, u.text, letters))
    hits = dictionary.prefix_indexes().spelling.query(word, letters, limit=100_000)
    assert sorted(h.unit_id for h in hits) == expected


def test_confidence_samples(dictionary: DictionarySource):
    anchor = unit_from_text("confidence", DEFAULT_DIALECT_MAP)
    sound = dictionary.suggest_prefix([anchor], SoundPrefix(min_score=0.5, k=2), limit=15, exclude=frozenset())
    spelling = dictionary.suggest_prefix([anchor], SpellingPrefix(min_letters=3), limit=15, exclude=frozenset())
    logger.info("prefix.samples sound=%s", [(c.unit.text, round(c.score.score, 3)) for c in sound])
    logger.info("prefix.samples spelling=%s", [(c.unit.text, c.prefix_letters) for c in spelling])
    sound_texts = [c.unit.text for c in sound]
    assert "confidence" not in sound_texts and "confident" in sound_texts
    assert all(c.score.score >= 0.5 for c in sound)
    # most shared letters first ("confide" + n), spelling_score next (8/9 before 8/10), then id
    assert [c.unit.text for c in spelling][:4] == ["confident", "confidential", "confidentiality", "confidently"]
    shared = [c.prefix_letters for c in spelling]
    assert shared == sorted(shared, reverse=True)
    assert all(c.unit.text.startswith("con") and c.prefix_letters and c.prefix_letters >= 3 for c in spelling)


def _best_of(fn, runs: int = 3) -> float:
    fn()  # warm
    timings = []
    for _ in range(runs):
        start = time.perf_counter()
        fn()
        timings.append((time.perf_counter() - start) * 1000)
    return min(timings)


@pytest.mark.timing
@pytest.mark.parametrize("word,k", [("confidence", 2), ("confidence", 3), ("cat", 1), ("station", 2), ("other", 2), ("letter", 4)])
def test_warm_front_query_within_budget(dictionary: DictionarySource, word: str, k: int):
    front = dictionary.prefix_indexes().front
    pron = pronounce(word)
    hits: list = []

    def run() -> None:
        hits[:] = front.query(pron, k=k, min_score=0.5, limit=5000)

    best = _best_of(run)
    logger.info("prefix.timing mode=sound word=%s k=%d hits=%d best_ms=%.2f", word, k, len(hits), best)
    assert hits
    assert best < BUDGET_MS, f"{word}@{k}: {best:.1f} ms"


@pytest.mark.timing
@pytest.mark.parametrize("word,letters", [("confidence", 2), ("confidence", 3), ("station", 3), ("re", 2)])
def test_warm_spelling_query_within_budget(dictionary: DictionarySource, word: str, letters: int):
    spelling = dictionary.prefix_indexes().spelling
    hits: list = []

    def run() -> None:
        hits[:] = spelling.query(word, letters, limit=5000)

    best = _best_of(run)
    logger.info("prefix.timing mode=spelling word=%s letters=%d hits=%d best_ms=%.2f", word, letters, len(hits), best)
    assert hits
    assert best < BUDGET_MS, f"{word}/{letters}: {best:.1f} ms"
