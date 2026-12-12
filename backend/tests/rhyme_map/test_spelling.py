"""Spelling prefix groups: greedy longest shared prefix first."""

from app.services.phonetics.dialect import DEFAULT_DIALECT_MAP
from app.services.phonetics.map.candidates import spelling_candidates
from app.services.phonetics.map.spelling import spelling_groups
from app.services.phonetics.map.types import SpellingMode

from .helpers import assert_map_invariants, map_lines, member_texts

D = DEFAULT_DIALECT_MAP


def _groups(lines, min_letters=3):
    ml = map_lines(lines)
    return spelling_groups(spelling_candidates(ml, "s", D), ml, SpellingMode(min_letters))


def test_confidants_confidence():
    [group] = _groups(["confidants with confidence"])
    assert member_texts(group) == ["confidants", "confidence"]
    assert group.label == "confid"
    assert [m.prefix_letters for m in group.members] == [6, 6]
    assert group.cohesion == 0.6  # 6 / 10 both ways
    assert group.band == "near"  # a spelling group is at least near
    # "con" + "fid" hold the first six letters
    assert [len(m.cells) for m in group.members] == [2, 2]
    assert_map_invariants([group])


def test_greedy_longest_first():
    [group] = _groups(["confidants", "confidence and confident"])
    assert member_texts(group) == ["confidence", "confident"]
    assert group.label == "confiden"


def test_shorter_prefix_groups_what_is_left():
    groups = _groups(["confidence confident", "construct conscious"])
    assert [g.label for g in groups] == ["confiden", "cons"]


def test_min_prefix_letters():
    [group] = _groups(["butter button"], 3)
    assert group.label == "butt"
    assert _groups(["butter button"], 5) == []
    assert _groups(["cat cap"], 3) == []
    [group] = _groups(["cat cap"], 2)
    assert group.label == "ca"


def test_repeats_are_not_members():
    [group] = _groups(["capital capital capitol"])
    assert member_texts(group) == ["capital", "capitol"]
    assert group.members[0].pos.word_start == 0


def test_only_repeats_make_no_group():
    assert _groups(["money money"]) == []


def test_punctuation_and_case_ignored():
    [group] = _groups(["Confidants, with CONFIDENCE!"])
    assert member_texts(group) == ["Confidants,", "CONFIDENCE!"]
    assert group.label == "confid"
