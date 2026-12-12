"""Pair graphs: which spans may pair, their scores and coloured depth."""

import pytest

from app.services.phonetics.dialect import DEFAULT_DIALECT_MAP
from app.services.phonetics.front import front_score
from app.services.phonetics.map.candidates import rhyme_candidates, sound_candidates
from app.services.phonetics.map.pairs import rhyme_graph, sound_graph
from app.services.phonetics.map.types import RhymeMode, SoundMode

from .helpers import map_lines

D = DEFAULT_DIALECT_MAP


def _ids(cands, *texts):
    by_text = {c.text: c.id for c in cands}
    return [by_text[t] for t in texts]


def test_rhyme_pairs_on_one_line():
    cands = rhyme_candidates(map_lines(["you copy my flow but it's sloppy, can't top be"]), "s", D)
    graph = rhyme_graph(cands, RhymeMode())
    copy, sloppy, top_be = _ids(cands, "copy", "sloppy,", "top be")
    assert graph.edge(copy, sloppy) is not None
    assert graph.edge(copy, sloppy).score == 1.0
    assert graph.edge(copy, sloppy).depth == 2
    assert graph.edge(sloppy, copy) == graph.edge(copy, sloppy)
    assert graph.edge(copy, top_be).score == pytest.approx(0.8297, abs=1e-4)


def test_rhyme_dominated_longer_reading_is_dropped():
    cands = rhyme_candidates(map_lines(["you copy my flow but it's sloppy, can't top be"]), "s", D)
    graph = rhyme_graph(cands, RhymeMode())
    copy, its_sloppy = _ids(cands, "copy", "it's sloppy,")
    # "it's sloppy" adds nothing over "sloppy" at depth 2
    assert graph.edge(copy, its_sloppy) is None


def test_repeated_word_never_pairs():
    cands = rhyme_candidates(map_lines(["sloppy", "so sloppy"]), "s", D)
    graph = rhyme_graph(cands, RhymeMode())
    a, b = _ids(cands, "sloppy", "so sloppy")
    assert graph.edge(a, b) is None
    assert graph.conflict(a, b)


def test_overlapping_spans_conflict():
    cands = rhyme_candidates(map_lines(["copy that sloppy"]), "s", D)
    graph = rhyme_graph(cands, RhymeMode())
    copy_that = _ids(cands, "copy that")[0]
    copy = _ids(cands, "copy")[0]
    assert graph.conflict(copy, copy_that)
    assert not graph.conflict(copy, _ids(cands, "sloppy")[0])


def test_min_score_filters_edges():
    cands = rhyme_candidates(map_lines(["you copy my flow but it's sloppy, can't top be"]), "s", D)
    copy, top_be = _ids(cands, "copy", "top be")
    assert rhyme_graph(cands, RhymeMode(min_score=0.95)).edge(copy, top_be) is None


def test_rhyme_raw_scores_any_pair():
    cands = rhyme_candidates(map_lines(["copy flow"]), "s", D)
    graph = rhyme_graph(cands, RhymeMode())
    copy, flow = _ids(cands, "copy", "flow")
    assert graph.edge(copy, flow) is None
    assert 0.0 <= graph.raw(copy, flow) < 0.75


def test_sound_pairs_share_a_front():
    cands = sound_candidates(map_lines(["confidants with confidence"]), "s", D)
    graph = sound_graph(cands, SoundMode())
    a, b = _ids(cands, "confidants", "confidence")
    edge = graph.edge(a, b)
    assert edge is not None
    expected = front_score(cands[a].unit.effective_pronunciation, cands[b].unit.effective_pronunciation, 3)
    assert edge.score == pytest.approx(expected.score)
    assert edge.score == pytest.approx(0.9489, abs=1e-4)
    assert edge.depth == expected.match_depth


def test_sound_gate_failures_do_not_pair():
    cands = sound_candidates(map_lines(["bat cat bit"]), "s", D)
    graph = sound_graph(cands, SoundMode())
    bat, cat, bit = _ids(cands, "bat", "cat", "bit")
    assert graph.edge(bat, cat) is None
    assert graph.edge(bat, bit) is None


def test_sound_same_first_word_never_pairs():
    cands = sound_candidates(map_lines(["money talks", "money"]), "s", D)
    graph = sound_graph(cands, SoundMode())
    money_talks, money = _ids(cands, "money talks", "money")
    assert graph.conflict(money_talks, money)
    assert graph.edge(money_talks, money) is None


def test_longer_reading_beats_a_shallower_one():
    cands = rhyme_candidates(map_lines(["you copy my flow but it's sloppy, can't top be"]), "s", D)
    graph = rhyme_graph(cands, RhymeMode())
    copy, sloppy, be, top_be = _ids(cands, "copy", "sloppy,", "be", "top be")
    # "be" / "copy" rhymes perfectly on one syllable, "top be" / "copy" on two: the longer wins
    assert graph.edge(copy, be) is None
    assert graph.edge(sloppy, be) is None
    assert graph.edge(copy, top_be).depth == 2
