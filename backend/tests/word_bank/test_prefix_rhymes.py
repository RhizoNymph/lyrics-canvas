"""rank_prefix: the word bank's "Shares a prefix with" view, pure."""

from __future__ import annotations

import pytest

from app.services.phonetics import DEFAULT_DIALECT_MAP, unit_from_text
from app.services.phonetics.front import front_score, spelling_score
from app.services.phonetics.prefix import SoundPrefix, SpellingPrefix
from app.services.word_bank.phonetic import phonetic_words
from app.services.word_bank.rhymes import rank_prefix

WORDS = phonetic_words([(str(i), w) for i, w in enumerate(("confident", "Conference", "con", "cat", "rain", "rainbow", "夜"))])


def _anchor(text: str):
    return unit_from_text(text, DEFAULT_DIALECT_MAP)


def test_sound_matches_front_score_and_sorts():
    anchor = _anchor("confidence")
    found = rank_prefix("confidence", anchor, WORDS, SoundPrefix(min_score=0.3, k=2), limit=10)
    assert {m.word.text for m in found} == {"confident", "Conference", "con"}
    for m in found:
        expected = front_score(anchor.effective_pronunciation, m.word.unit.effective_pronunciation, 2)
        assert (m.score, m.match_depth, m.prefix_letters) == (expected.score, expected.match_depth, None)
    keys = [(-m.score, -m.match_depth, m.word.sort_key) for m in found]
    assert keys == sorted(keys)


def test_sound_default_k_is_the_anchor_front_length():
    anchor = _anchor("confidence")
    found = {m.word.text: m for m in rank_prefix("confidence", anchor, WORDS, SoundPrefix(min_score=0.0), limit=10)}
    expected = front_score(anchor.effective_pronunciation, found["con"].word.unit.effective_pronunciation, 3)
    assert found["con"].score == expected.score


def test_exclusions_and_limit():
    anchor = _anchor("Confident")
    found = rank_prefix("Confident", anchor, WORDS, SoundPrefix(min_score=0.3, k=2), limit=10, exclude_text="Confident")
    assert "confident" not in [m.word.text for m in found]
    found = rank_prefix("Confident", anchor, WORDS, SoundPrefix(min_score=0.3, k=2), limit=10, exclude_id="0")
    assert "confident" not in [m.word.text for m in found]
    assert len(rank_prefix("Confident", anchor, WORDS, SoundPrefix(min_score=0.3, k=2), limit=1)) == 1
    with pytest.raises(ValueError):
        rank_prefix("x", anchor, WORDS, SoundPrefix(min_score=0.3), limit=0)


def test_spelling_needs_no_pronunciation():
    found = rank_prefix("rainy", None, WORDS, SpellingPrefix(min_letters=3), limit=10)
    assert [(m.word.text, m.prefix_letters, m.score) for m in found] == [
        ("rain", 4, 1.0),
        ("rainbow", 4, spelling_score("rainy", "rainbow")),
    ]
    assert rank_prefix("cat", None, WORDS, SoundPrefix(min_score=0.0), limit=10) == []


def test_spelling_orders_by_shared_letters_before_score():
    found = rank_prefix("confidential", None, WORDS, SpellingPrefix(min_letters=3), limit=10)
    assert [(m.word.text, m.prefix_letters) for m in found] == [("confident", 9), ("Conference", 4), ("con", 3)]
    assert found[1].score < found[2].score == 1.0  # Conference (4/10) before con (3/3)
