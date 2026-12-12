"""The whole engine on realistic lines: internal rhymes, a 4-line verse, prefixes."""

import time

import pytest

from app.services.phonetics.dialect import DEFAULT_DIALECT_MAP
from app.services.phonetics.map import RhymeMode, SoundMode, SpellingMode, build_map
from app.services.phonetics.map.candidates import word_key

from .helpers import assert_map_invariants, find_group, map_lines, member_texts

D = DEFAULT_DIALECT_MAP

INTERNAL = ["you copy my flow but it's sloppy, can't top be"]
VERSE = [
    "the city is pretty when the lights are low",
    "I'm feeling gritty but I'm moving slow",
    "nitty gritty in the afterglow",
    "witty and ready and I'm set to go",
]
STEADY = [
    "I keep it steady when the pressure on",
    "already heavy and the weather wrong",
    "ready or not it's better long",
    "I hold my letter in the rain",
]
PREFIX = ["confidants with confidence", "I confide in the conflict, conscious of the cost"]


def _map(lines, mode=RhymeMode()):
    groups = build_map(map_lines(lines), mode, snippet_id="s", dialect=D)
    assert_map_invariants(groups, key=lambda text: word_key(text, last=not isinstance(mode, SoundMode)))
    return groups


def test_internal_rhymes_on_one_line():
    [group] = _map(INTERNAL)
    assert member_texts(group) == ["copy", "sloppy,", "top be"]
    assert group.lines_covered == 1
    assert group.label == "AA-P-IY"
    assert group.band == "strong"
    assert group.syllable_count == 2
    # every member colours two syllables; "top be" spans two words
    assert [[c.cell_index for c in m.cells] for m in group.members] == [[1, 2], [7, 8], [10, 11]]
    assert [c.word_index for c in group.members[2].cells] == [8, 9]


def test_four_line_verse_end_and_internal_rhymes():
    groups = _map(VERSE)
    itty, ow = groups[0], groups[1]
    assert member_texts(itty) == ["city", "pretty", "gritty", "nitty", "witty"]
    assert itty.lines_covered == 4 and itty.band == "perfect" and itty.label == "IH-T-IY"
    assert member_texts(ow) == ["low", "slow", "afterglow", "go"]
    assert ow.lines_covered == 4 and ow.label == "OW"
    # afterglow colours its last syllable only (the match is one syllable deep)
    assert [len(m.cells) for m in ow.members] == [1, 1, 1, 1]
    # the second "gritty" repeats a member's word, so it is not in the -itty group
    assert [m.pos.line_index for m in itty.members].count(2) == 1
    assert all(g.lines_covered <= 4 for g in groups)


def test_multi_word_end_rhymes():
    groups = _map(STEADY)
    eddy = find_group(groups, "steady")
    assert eddy is not None and member_texts(eddy) == ["steady", "already", "heavy", "ready"]
    tail = find_group(groups, "pressure on")
    assert tail is not None
    assert member_texts(tail) == ["pressure on", "weather wrong", "better long"]
    assert tail.syllable_count == 3
    assert groups[0] in (eddy, tail)


def test_strength_threshold_keeps_only_strong_groups():
    groups = _map(VERSE, RhymeMode(min_score=0.95))
    assert groups and all(g.band == "perfect" for g in groups)
    assert find_group(groups, "moving") is None


def test_sound_prefix():
    groups = _map(PREFIX, SoundMode())
    group = find_group(groups, "confidants")
    assert group is not None
    assert member_texts(group) == ["confidants", "confidence"]
    assert group.label == "K-AA-N-F-AH"
    assert group.cohesion == pytest.approx(0.9489, abs=1e-4)
    # the leading syllables that score >= 0.8: con-fi
    assert [[c.cell_index for c in m.cells] for m in group.members] == [[0, 1], [4, 5]]


def test_spelling_prefix():
    groups = _map(PREFIX, SpellingMode())
    labels = {g.label: member_texts(g) for g in groups}
    assert labels["confide"] == ["confidence", "confide"]
    assert labels["conf"] == ["confidants", "conflict,"]
    assert all(m.prefix_letters == len(g.label) for g in groups for m in g.members)


def test_rests_shift_cell_indexes():
    [group] = _map(["copy _ sloppy"])
    assert [[c.cell_index for c in m.cells] for m in group.members] == [[0, 1], [3, 4]]


def test_nothing_to_map():
    assert _map(["hello"]) == ()
    assert _map(["the a of"]) == ()
    assert _map(["sloppy sloppy"]) == ()


def test_deterministic():
    assert build_map(map_lines(VERSE), RhymeMode(), snippet_id="s", dialect=D) == build_map(
        map_lines(VERSE), RhymeMode(), snippet_id="s", dialect=D
    )


def test_sixteen_long_lines_are_fast():
    lines = [f"{v} and the {w} {x} keeps rolling {y}" for v, w, x, y in zip(
        VERSE * 4, ["city", "pretty", "gritty", "witty"] * 4, ["steady", "ready", "heavy", "petty"] * 4,
        ["slow", "low", "go", "flow"] * 4,
    )]
    ml = map_lines(lines)
    started = time.perf_counter()
    for mode in (RhymeMode(), SoundMode(), SpellingMode()):
        groups = build_map(ml, mode, snippet_id="s", dialect=D)
        assert len(groups) <= 24
    assert time.perf_counter() - started < 5.0
