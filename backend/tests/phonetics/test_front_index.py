"""FrontIndex: sound-prefix lookup, checked against brute-force ``front_score`` over a word list."""

from __future__ import annotations

import pytest

from app.services.phonetics import DEFAULT_DIALECT_MAP, pronounce
from app.services.phonetics.dialect import DialectMap
from app.services.phonetics.errors import RhymeIndexError, RhymeQueryError
from app.services.phonetics.front import front_score
from app.services.phonetics.front_index import FrontIndex
from app.services.phonetics.types import Provenance, Unit
from app.services.phonetics.units import dict_unit_id, unit_from_text

WORDS = (
    "confidence", "confidants", "confident", "con", "conference", "conflict", "constant", "conscious", "construct",
    "contact", "comfort", "common", "cottage", "copper", "cat", "cap", "capital", "capitol", "captain", "cabin",
    "bat", "bit", "butter", "button", "bus", "bubble", "other", "utter", "under", "apple", "applause", "after",
    "monster", "monday", "money", "mother", "remember", "remind", "dinner", "dinosaur", "station", "stay",
    "stable", "nation", "night", "nice", "ninety", "letter", "lettuce", "level", "orange", "oracle", "ocean",
    "open", "opal", "tomorrow", "tomato", "summer", "sunny", "sun", "some", "sum", "silver", "simple",
)


def _unit(word: str, dialect: DialectMap = DEFAULT_DIALECT_MAP) -> Unit:
    return unit_from_text(word, dialect, id=dict_unit_id(word), provenance=Provenance.dictionary, ephemeral=False)


@pytest.fixture(scope="module")
def units() -> list[Unit]:
    return [_unit(w) for w in WORDS]


@pytest.fixture(scope="module")
def index(units: list[Unit]) -> FrontIndex:
    idx = FrontIndex(DEFAULT_DIALECT_MAP)
    for u in units:
        idx.insert(u)
    return idx


def _brute(units: list[Unit], word: str, k: int, min_score: float, exclude: frozenset[str] = frozenset()):
    anchor = DEFAULT_DIALECT_MAP.apply(pronounce(word))
    found = []
    for u in units:
        if u.id in exclude:
            continue
        result = front_score(anchor, u.effective_pronunciation, k)
        if result.score > 0 and result.score >= min_score:
            found.append((u.id, result))
    found.sort(key=lambda item: (-item[1].score, -item[1].match_depth, item[0]))
    return found


@pytest.mark.parametrize("word", ["confidence", "cat", "butter", "other", "monster", "station", "sun", "apple", "open"])
@pytest.mark.parametrize("k", [1, 2, 3, 4])
@pytest.mark.parametrize("min_score", [0.0, 0.5, 0.8, 1.0])
def test_query_equals_brute_force(index: FrontIndex, units: list[Unit], word: str, k: int, min_score: float):
    hits = index.query(pronounce(word), k=k, min_score=min_score, limit=1000)
    expected = _brute(units, word, k, min_score)
    assert [(h.unit_id, h.score) for h in hits] == expected


def test_exclude_and_limit(index: FrontIndex, units: list[Unit]):
    exclude = frozenset({"dict:confidence", "dict:confident"})
    hits = index.query(pronounce("confidence"), k=2, min_score=0.5, limit=3, exclude=exclude)
    assert [h.unit_id for h in hits] == [uid for uid, _ in _brute(units, "confidence", 2, 0.5, exclude)][:3]
    assert not exclude.intersection(h.unit_id for h in hits)


def test_identical_pronunciations_are_not_excluded_by_the_index(index: FrontIndex):
    hits = index.query(pronounce("confidence"), k=3, min_score=0.9, limit=10)
    assert hits[0].unit_id == "dict:confidence" and hits[0].score.score == 1.0


def test_confidence_family(index: FrontIndex):
    ids = [h.unit_id for h in index.query(pronounce("confidence"), k=2, min_score=0.75, limit=50)]
    assert {"dict:confidants", "dict:confident"} <= set(ids)
    assert "dict:construct" not in ids  # gate: K AH N vs K AA N
    assert "dict:cat" not in ids


def test_gate_failures_are_absent(index: FrontIndex):
    ids = [h.unit_id for h in index.query(pronounce("bat"), k=2, min_score=0.0, limit=100)]
    assert "dict:cat" not in ids and "dict:bit" not in ids


def test_multi_word_units_use_their_first_syllable(index: FrontIndex):
    idx = FrontIndex(DEFAULT_DIALECT_MAP)
    phrase = unit_from_text("constant motion", DEFAULT_DIALECT_MAP, id="text:cm")
    idx.insert(phrase)
    idx.insert(_unit("cat"))
    hits = idx.query(pronounce("constance"), k=2, min_score=0.5, limit=10)
    assert [h.unit_id for h in hits] == ["text:cm"]
    assert hits[0].score == front_score(DEFAULT_DIALECT_MAP.apply(pronounce("constance")), phrase.effective_pronunciation, 2)


def test_len_contains_get_and_reinsert(index: FrontIndex):
    assert len(index) == len(WORDS)
    assert "dict:cat" in index and index.get("dict:cat") is not None
    index.insert(_unit("cat"))
    assert len(index) == len(WORDS)
    assert index.get("dict:nope") is None


def test_query_validation(index: FrontIndex):
    with pytest.raises(RhymeQueryError):
        index.query(pronounce("cat"), k=0, min_score=0.5, limit=5)
    with pytest.raises(RhymeQueryError):
        index.query(pronounce("cat"), k=5, min_score=0.5, limit=5)
    with pytest.raises(RhymeQueryError):
        index.query(pronounce("cat"), k=1, min_score=1.5, limit=5)
    with pytest.raises(RhymeQueryError):
        index.query(pronounce("cat"), k=1, min_score=0.5, limit=0)


def test_dialect_mismatch_is_an_index_error():
    idx = FrontIndex(DEFAULT_DIALECT_MAP)
    with pytest.raises(RhymeIndexError):
        idx.insert(_unit("cat", DialectMap(rules=())))


def test_query_applies_the_index_dialect(units: list[Unit]):
    plain = DialectMap(rules=())
    idx = FrontIndex(plain)
    for w in ("pin", "pen", "pit"):
        idx.insert(_unit(w, plain))
    hits = idx.query(pronounce("pin"), k=1, min_score=0.0, limit=10)
    expected = sorted(
        (
            (u.id, front_score(plain.apply(pronounce("pin")), u.effective_pronunciation, 1))
            for u in (_unit(w, plain) for w in ("pin", "pen", "pit"))
        ),
        key=lambda item: (-item[1].score, -item[1].match_depth, item[0]),
    )
    assert [(h.unit_id, h.score) for h in hits] == [e for e in expected if e[1].score > 0]
