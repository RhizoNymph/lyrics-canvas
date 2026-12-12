"""SpellingIndex: leading-letter lookup, checked against brute-force ``spelling_match``/``spelling_score``."""

from __future__ import annotations

import pytest

from app.services.phonetics import DEFAULT_DIALECT_MAP
from app.services.phonetics.errors import RhymeQueryError
from app.services.phonetics.front import spelling_match, spelling_prefix, spelling_score
from app.services.phonetics.spelling_index import SpellingIndex
from app.services.phonetics.types import Provenance, Unit
from app.services.phonetics.units import dict_unit_id, unit_from_text

WORDS = (
    "confidence", "confidants", "confident", "con", "conference", "conflict", "constant", "conscious", "construct",
    "contact", "comfort", "common", "capital", "capitol", "captain", "cap", "cat", "catalog", "can't", "cant",
    "Con-Man", "over", "overt", "overture", "o'er", "rain", "rainbow", "raining", "rainy", "rhyme", "rhythm",
)


def _unit(text: str) -> Unit:
    return unit_from_text(text, DEFAULT_DIALECT_MAP, id=dict_unit_id(text), provenance=Provenance.dictionary, ephemeral=False)


@pytest.fixture(scope="module")
def units() -> list[Unit]:
    return [_unit(w) for w in WORDS]


@pytest.fixture(scope="module")
def index(units: list[Unit]) -> SpellingIndex:
    return SpellingIndex(units)


def _brute(units: list[Unit], text: str, min_letters: int, exclude: frozenset[str] = frozenset()):
    found = [
        (u.id, spelling_prefix(text, u.text), spelling_score(text, u.text))
        for u in units
        if u.id not in exclude and spelling_match(text, u.text, min_letters)
    ]
    # shared letters first (longer common prefix = stronger idea), then spelling_score, then id
    found.sort(key=lambda item: (-item[1], -item[2], item[0]))
    return found


@pytest.mark.parametrize("text", ["confidence", "Con", "capitol", "rain", "over", "cant", "rhy", "zzz", "c", "Confi-dent!"])
@pytest.mark.parametrize("min_letters", [2, 3, 4, 5, 8])
def test_query_equals_brute_force(index: SpellingIndex, units: list[Unit], text: str, min_letters: int):
    hits = index.query(text, min_letters, limit=1000)
    assert [(h.unit_id, h.shared, h.score) for h in hits] == _brute(units, text, min_letters)


def test_identical_letters_are_never_returned(index: SpellingIndex):
    ids = [h.unit_id for h in index.query("CANT", 2, limit=100)]
    assert "dict:cant" not in ids and "dict:can't" not in ids  # same letters "cant"
    assert "dict:cat" in ids


def test_hyphens_and_apostrophes_are_ignored(index: SpellingIndex):
    hits = {h.unit_id: h for h in index.query("conman", 3, limit=100)}
    assert "dict:Con-Man" not in hits  # letters "conman" equal the anchor's
    assert hits["dict:con"].shared == 3 and hits["dict:con"].score == 1.0


def test_exclude_and_limit(index: SpellingIndex, units: list[Unit]):
    exclude = frozenset({"dict:confident"})
    hits = index.query("confidence", 3, limit=4, exclude=exclude)
    assert [h.unit_id for h in hits] == [uid for uid, _, _ in _brute(units, "confidence", 3, exclude)][:4]


def test_anchor_shorter_than_min_has_no_matches(index: SpellingIndex):
    assert index.query("co", 3, limit=10) == []
    assert index.query("", 2, limit=10) == []


def test_query_validation(index: SpellingIndex):
    with pytest.raises(RhymeQueryError):
        index.query("rain", 3, limit=0)
    with pytest.raises(RhymeQueryError):
        index.query("rain", 0, limit=5)
