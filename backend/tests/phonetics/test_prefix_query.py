"""common_front and the prefix source adapters: every anchor must share the front, weakest score wins."""

from __future__ import annotations

import pytest

from app.services.phonetics import DEFAULT_DIALECT_MAP
from app.services.phonetics.front import front_score, spelling_prefix, spelling_score
from app.services.phonetics.prefix import PrefixIndexes, SoundPrefix, SpellingPrefix, common_front, front_k
from app.services.phonetics.sources.notes import NotesSource
from app.services.phonetics.types import Provenance, Unit
from app.services.phonetics.units import dict_unit_id, unit_from_text

WORDS = (
    "confidence", "confident", "confidants", "conference", "constant", "content", "contest", "comfort",
    "cat", "captain", "capital", "rain", "rainbow", "raining", "rainy", "railing", "radio",
)


def _unit(word: str) -> Unit:
    return unit_from_text(word, DEFAULT_DIALECT_MAP, id=dict_unit_id(word), provenance=Provenance.dictionary, ephemeral=False)


def _anchor(text: str) -> Unit:
    return unit_from_text(text, DEFAULT_DIALECT_MAP)


@pytest.fixture(scope="module")
def indexes() -> PrefixIndexes:
    return PrefixIndexes.build([_unit(w) for w in WORDS], DEFAULT_DIALECT_MAP)


def test_sound_single_anchor_matches_front_score(indexes: PrefixIndexes):
    anchor = _anchor("confidence")
    found = common_front(indexes, [anchor], SoundPrefix(min_score=0.5, k=2))
    by_id = {m.unit.id: m for m in found}
    assert "dict:confident" in by_id and "dict:cat" not in by_id
    for match in found:
        expected = front_score(anchor.effective_pronunciation, match.unit.effective_pronunciation, 2)
        assert match.scores == (expected,)
        assert match.prefix_letters is None


def test_identical_text_and_anchor_ids_are_excluded(indexes: PrefixIndexes):
    anchor = _anchor("Confidence")
    ids = [m.unit.id for m in common_front(indexes, [anchor], SoundPrefix(min_score=0.5, k=3))]
    assert "dict:confidence" not in ids  # same text, different case
    same_id = _unit("confident")
    ids = [m.unit.id for m in common_front(indexes, [same_id], SoundPrefix(min_score=0.5, k=3))]
    assert "dict:confident" not in ids


def test_every_anchor_must_share_the_front(indexes: PrefixIndexes):
    a, b = _anchor("confidence"), _anchor("constant")
    both = common_front(indexes, [a, b], SoundPrefix(min_score=0.5, k=1))
    only_a = {m.unit.id for m in common_front(indexes, [a], SoundPrefix(min_score=0.5, k=1))}
    only_b = {m.unit.id for m in common_front(indexes, [b], SoundPrefix(min_score=0.5, k=1))}
    assert {m.unit.id for m in both} == only_a & only_b
    for match in both:
        assert len(match.scores) == 2
        assert match.scores[match.weakest].score == min(s.score for s in match.scores)
    assert common_front(indexes, [a, _anchor("rain")], SoundPrefix(min_score=0.5, k=1)) == []


def test_default_k_is_the_anchor_front_length(indexes: PrefixIndexes):
    assert front_k(_anchor("confidence"), SoundPrefix(min_score=0.5)) == 3
    assert front_k(_anchor("cat"), SoundPrefix(min_score=0.5)) == 1
    assert front_k(_anchor("unbelievably"), SoundPrefix(min_score=0.5)) == 4
    assert front_k(_anchor("cat"), SoundPrefix(min_score=0.5, k=3)) == 3


def test_spelling_scores_and_letters(indexes: PrefixIndexes):
    found = common_front(indexes, [_anchor("raining")], SpellingPrefix(min_letters=3))
    by_text = {m.unit.text: m for m in found}
    assert set(by_text) == {"rain", "rainbow", "rainy", "railing"}
    for text, match in by_text.items():
        assert match.prefix_letters == spelling_prefix("raining", text)
        assert match.scores[0].score == spelling_score("raining", text)
        assert match.scores[0].match_depth == 0


def test_spelling_multi_anchor_takes_the_fewest_letters(indexes: PrefixIndexes):
    found = common_front(indexes, [_anchor("rainy"), _anchor("rail")], SpellingPrefix(min_letters=3))
    by_text = {m.unit.text: m for m in found}
    assert set(by_text) == {"rain", "rainbow", "raining", "railing"}
    assert by_text["rainbow"].prefix_letters == 3  # "rai" with rail, "rain" with rainy


def test_notes_source_suggest_prefix_takes_the_best_anchor():
    """Like rhyme mode: a candidate needs one anchor; it is scored by (and points at) the best one."""
    units = [_unit(w) for w in WORDS]
    source = NotesSource(units, DEFAULT_DIALECT_MAP)
    a, b = _anchor("confidence"), _anchor("rainy")
    found = source.suggest_prefix([a, b], SoundPrefix(min_score=0.5, k=2), limit=100, exclude=frozenset())
    assert found and all(c.source == "notes" for c in found)
    texts = {c.unit.text for c in found}
    assert {"confident", "rain", "rainbow"} <= texts  # one anchor each
    keys = [(-c.score.score, -c.score.match_depth, c.unit.id) for c in found]
    assert keys == sorted(keys)
    for c in found:
        scores = [front_score(x.effective_pronunciation, c.unit.effective_pronunciation, 2) for x in (a, b)]
        best = max(range(2), key=lambda i: (scores[i].score, scores[i].match_depth, -i))
        assert c.score == scores[best]
        assert c.best_anchor_id == (a, b)[best].id
    assert len(source.suggest_prefix([a], SoundPrefix(min_score=0.5, k=2), limit=2, exclude=frozenset())) == 2


def test_suggest_prefix_never_returns_an_anchor_or_its_text():
    source = NotesSource([_unit(w) for w in WORDS], DEFAULT_DIALECT_MAP)
    anchors = [_unit("confident"), _anchor("Rainy")]
    found = source.suggest_prefix(anchors, SoundPrefix(min_score=0.3, k=1), limit=100, exclude=frozenset())
    texts = {c.unit.text for c in found}
    assert "confident" not in texts and "rainy" not in texts
    assert "confidence" in texts and "rain" in texts


def test_spelling_ranks_by_shared_letters_and_best_anchor():
    source = NotesSource([_unit(w) for w in WORDS], DEFAULT_DIALECT_MAP)
    found = source.suggest_prefix(
        [_anchor("confidently"), _anchor("raid")], SpellingPrefix(min_letters=3), limit=100, exclude=frozenset()
    )
    rows = [(c.unit.text, c.prefix_letters) for c in found]
    # confident 9 letters, confidence 8, confidants 6 ("confid"), conference 4, then 3-letter matches
    assert rows[:4] == [("confident", 9), ("confidence", 8), ("confidants", 6), ("conference", 4)]
    shared = [letters for _, letters in rows]
    assert shared == sorted(shared, reverse=True)
    assert ("rain", 3) in rows and ("radio", 2) not in rows


def test_notes_source_spelling_sets_prefix_letters():
    source = NotesSource([_unit(w) for w in WORDS], DEFAULT_DIALECT_MAP)
    found = source.suggest_prefix([_anchor("rain")], SpellingPrefix(min_letters=4), limit=10, exclude=frozenset({"dict:rainy"}))
    assert [(c.unit.text, c.prefix_letters) for c in found] == [("rainbow", 4), ("raining", 4)]
    assert all(c.score.score == 1.0 for c in found)
