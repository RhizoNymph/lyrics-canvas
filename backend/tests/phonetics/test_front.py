"""Front (sound prefix) scorer and spelling prefix helpers (docs/features/rhyme_map.md#front-scorer)."""

import pytest

from app.services.phonetics import DEFAULT_DIALECT_MAP, pronounce
from app.services.phonetics.errors import RhymeQueryError
from app.services.phonetics.front import (
    DEFAULT_FRONT_WEIGHTS,
    FrontWeights,
    coda_similarity_left,
    front_score,
    spelling_letters,
    spelling_match,
    spelling_prefix,
    spelling_score,
)
from app.services.phonetics.score import DEPTH_WEIGHTS, MATCH_DEPTH_THRESHOLD, ZERO_SCORE, coda_similarity
from app.services.phonetics.types import Pronunciation, PronunciationSource, Syllable, WordPronunciation


def _p(text: str) -> Pronunciation:
    return DEFAULT_DIALECT_MAP.apply(pronounce(text))


def _f(a: str, b: str, k: int):
    return front_score(_p(a), _p(b), k)


def _syl(onset: tuple[str, ...], nucleus: str, coda: tuple[str, ...] = (), deletable: int = 0) -> Syllable:
    return Syllable(onset=onset, nucleus=nucleus, coda=coda, stress=1, deletable_coda=deletable)


def _pron(*syllables: Syllable) -> Pronunciation:
    return Pronunciation(words=(WordPronunciation(word="x", syllables=syllables, source=PronunciationSource.override),))


# --- weights ---------------------------------------------------------------------------------


def test_default_weights():
    assert DEFAULT_FRONT_WEIGHTS == FrontWeights(onset=1.0, vowel=1.0, coda=0.5)


@pytest.mark.parametrize(
    "kwargs",
    [{"onset": -0.1}, {"vowel": -1.0}, {"coda": -0.5}, {"onset": 0.0, "vowel": 0.0}],
)
def test_invalid_weights_raise(kwargs):
    with pytest.raises(RhymeQueryError):
        FrontWeights(**kwargs)


def test_coda_only_zero_is_allowed():
    FrontWeights(coda=0.0)
    FrontWeights(onset=0.0)
    FrontWeights(vowel=0.0)


# --- k validation ----------------------------------------------------------------------------


@pytest.mark.parametrize("k", [0, 5, -1])
def test_k_out_of_range_raises(k):
    with pytest.raises(RhymeQueryError):
        front_score(_p("cat"), _p("cat"), k)


@pytest.mark.parametrize("k", [1, 2, 3, 4])
def test_k_in_range_is_accepted(k):
    assert front_score(_p("confidence"), _p("confidence"), k).score == 1.0


# --- gate ------------------------------------------------------------------------------------


def test_gate_different_first_onset_scores_zero():
    assert _f("bat", "cat", 1) == ZERO_SCORE
    assert _f("capital", "hospital", 3) == ZERO_SCORE


def test_gate_distant_first_vowel_scores_zero():
    assert _f("bat", "bit", 1) == ZERO_SCORE
    # CMU reduces con- in construct to AH (K AH N) but not in conscious (K AA N)
    assert _f("construct", "conscious", 2) == ZERO_SCORE


def test_gate_partial_onset_overlap_still_fails():
    # "st" vs "s": left-aligned similarity < 1.0
    a = _pron(_syl(("S", "T"), "AE", ("N",)))
    b = _pron(_syl(("S",), "AE", ("N",)))
    assert front_score(a, b, 1) == ZERO_SCORE


def test_empty_onsets_match():
    a = _pron(_syl((), "AE", ("N",)), _syl(("D",), "ER"))
    b = _pron(_syl((), "AE", ("N",)), _syl(("D",), "ER"))
    assert front_score(a, b, 2).score == 1.0
    assert _f("apple", "apple", 2).score == 1.0


def test_empty_vs_filled_onset_fails_gate():
    a = _pron(_syl((), "AE", ("N",)))
    b = _pron(_syl(("K",), "AE", ("N",)))
    assert front_score(a, b, 1) == ZERO_SCORE


def test_near_vowel_passes_gate_when_close():
    # same onset, identical vowel but different coda in a single syllable: coda is the deepest, excluded
    a = _pron(_syl(("K",), "AE", ("T",)))
    b = _pron(_syl(("K",), "AE", ("P",)))
    assert front_score(a, b, 1).score == 1.0


# --- deepest coda excluded --------------------------------------------------------------------


def test_deepest_coda_is_excluded():
    # BUH.TER / BUH.TEN: the second syllables differ only in their (deepest) coda
    r = _f("butter", "button", 2)
    assert r.score == 1.0
    assert r.match_depth == 2
    # CMU: K AA N . F AH . D AE N T S vs K AA N . F AH . D AH N S; the deepest codas are ignored,
    # the third vowels (AE / AH) differ, so k=3 is high but not perfect
    assert _f("confidants", "confidence", 2).score == 1.0
    deep = _f("confidants", "confidence", 3)
    assert 0.9 < deep.score < 1.0
    assert deep.alignment[2].coda < 1.0  # computed, but not weighted


def test_inner_coda_counts():
    a = _pron(_syl(("K",), "AA", ("N",)), _syl(("F",), "IH"))
    b = _pron(_syl(("K",), "AA", ("M",)), _syl(("F",), "IH"))
    r = front_score(a, b, 2)
    assert 0.0 < r.score < 1.0
    assert r.alignment[0].coda < 1.0
    # at k=1 the first coda is the deepest and excluded
    assert front_score(a, b, 1).score == 1.0


# --- padding ---------------------------------------------------------------------------------


def test_padding_short_vs_long():
    a = _pron(_syl(("K",), "AA"))
    b = _pron(_syl(("K",), "AA", ("N",)), _syl(("F",), "IH"), _syl(("D",), "AH", ("N", "S")))
    r = front_score(a, b, 3)
    assert r.score == pytest.approx(DEPTH_WEIGHTS[0] / sum(DEPTH_WEIGHTS[:3]))
    assert r.match_depth == 1
    assert front_score(b, a, 3).score == pytest.approx(r.score)


def test_padding_bounded_by_longer_side():
    a = _pron(_syl(("K",), "AA"))
    b = _pron(_syl(("K",), "AA", ("N",)), _syl(("F",), "IH"))
    # max len is 2, so k=4 pads to 2
    assert front_score(a, b, 4).score == pytest.approx(DEPTH_WEIGHTS[0] / sum(DEPTH_WEIGHTS[:2]))


def test_identical_leading_syllables_over_full_depth_score_one():
    a = _pron(_syl(("K",), "AA", ("N",)), _syl(("F",), "IH"), _syl(("D",), "AH", ("N", "T", "S")))
    b = _pron(_syl(("K",), "AA", ("N",)), _syl(("F",), "IH"), _syl(("D",), "EH", ("N", "S")))
    assert front_score(a, b, 2).score == 1.0
    assert front_score(a, b, 3).score < 1.0


def test_empty_pronunciation_scores_zero():
    assert front_score(Pronunciation(words=()), _p("cat"), 2) == ZERO_SCORE


# --- alignment and match depth ---------------------------------------------------------------


def test_alignment_is_left_to_right():
    r = _f("confidence", "confidants", 3)
    assert [(x.a_index, x.b_index) for x in r.alignment] == [(0, 0), (1, 1), (2, 2)]


def test_match_depth_counts_leading_syllables():
    a = _pron(_syl(("K",), "AA", ("N",)), _syl(("S",), "AH"), _syl(("T",), "IY"))
    b = _pron(_syl(("K",), "AA", ("N",)), _syl(("G",), "OW"), _syl(("T",), "IY"))
    r = front_score(a, b, 3)
    assert r.alignment[0].total >= MATCH_DEPTH_THRESHOLD
    assert r.alignment[1].total < MATCH_DEPTH_THRESHOLD
    assert r.match_depth == 1


def test_symmetric():
    for a, b, k in [("construct", "conscious", 2), ("capital", "capitol", 3), ("confidence", "con", 4)]:
        ab = _f(a, b, k)
        ba = _f(b, a, k)
        assert ab.score == pytest.approx(ba.score)
        assert ab.match_depth == ba.match_depth


# --- coda_similarity_left -------------------------------------------------------------------


def test_coda_left_equal_is_one():
    s = _syl(("K",), "AE", ("N", "T"))
    assert coda_similarity_left(s, s) == 1.0


def test_coda_left_pairs_from_the_start():
    a = _syl((), "AE", ("N",))
    b = _syl((), "AE", ("N", "T"))
    # left: N=N, T unpaired -> 1 - 1/2; right-aligned would pair N/T first
    assert coda_similarity_left(a, b) == pytest.approx(0.5)
    assert coda_similarity_left(a, b) >= coda_similarity(a, b)


def test_coda_left_deletable_final_can_drop():
    a = _syl((), "AE", ("N", "D"), deletable=1)
    b = _syl((), "AE", ("N",))
    assert coda_similarity_left(a, b) == pytest.approx(1.0 - 0.25 / 2)


def test_coda_left_empty_vs_phone():
    a = _syl((), "AE", ())
    b = _syl((), "AE", ("T",))
    assert coda_similarity_left(a, b) == 0.0


# --- spelling --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "letters"),
    [
        ("Don't", "dont"),
        ("well-known", "wellknown"),
        ("New York", "newyork"),
        ("café", "café"),
        ("ROCK'N'ROLL", "rocknroll"),
        ("123 go!", "go"),
        ("", ""),
    ],
)
def test_spelling_letters(text, letters):
    assert spelling_letters(text) == letters


def test_spelling_prefix_and_score():
    assert spelling_prefix("confidence", "confidants") == 6
    assert spelling_score("confidence", "confidants") == pytest.approx(6 / 10)
    assert spelling_prefix("Con-fess", "confide") == 4
    assert spelling_score("con", "confidence") == 1.0
    assert spelling_prefix("bat", "cat") == 0
    assert spelling_score("bat", "cat") == 0.0


def test_spelling_score_empty_is_zero():
    assert spelling_score("", "abc") == 0.0
    assert spelling_score("!!", "abc") == 0.0
    assert spelling_prefix("", "") == 0


def test_spelling_match_needs_min_letters_and_different_words():
    assert spelling_match("confidence", "confidants", 3)
    assert spelling_match("con", "confidence", 3)
    assert not spelling_match("con", "confidence", 4)
    assert not spelling_match("Strong", "strong", 2)  # same letters: not a prefix match
    assert not spelling_match("don't", "dont", 2)
    assert not spelling_match("bat", "cat", 2)
