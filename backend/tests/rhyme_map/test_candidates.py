"""Candidate spans per mode: every line, every position."""

from app.services.phonetics.dialect import DEFAULT_DIALECT_MAP
from app.services.phonetics.map.candidates import (
    rhyme_candidates,
    sound_candidates,
    spelling_candidates,
    word_key,
)
from app.services.phonetics.pattern.spans import line_spans

from .helpers import map_lines

D = DEFAULT_DIALECT_MAP
LINES = ["you copy my flow but it's sloppy, can't top be", "confidants with confidence"]


def test_word_key_lowercases_and_strips_punctuation():
    assert word_key("Sloppy,") == "sloppy"
    assert word_key("it's") == "it's"
    assert word_key("'Copy!'") == "copy"
    assert word_key("top be") == "be"
    assert word_key("top be", last=False) == "top"


def test_rhyme_candidates_are_every_detection_span_of_every_line():
    lines = map_lines(LINES)
    cands = rhyme_candidates(lines, "s", D)
    expected = [s.pos for line in lines for s in line_spans("s", line.words, D)]
    assert [c.pos for c in cands] == expected
    assert [c.id for c in cands] == list(range(len(cands)))
    assert {c.pos.line_index for c in cands} == {0, 1}
    # internal spans, not only line ends
    texts = [c.text for c in cands]
    for text in ("copy", "sloppy,", "top be", "confidants", "confidence"):
        assert text in texts


def test_rhyme_candidates_keep_the_written_text_and_last_word_key():
    lines = map_lines(LINES)
    by_text = {c.text: c for c in rhyme_candidates(lines, "s", D)}
    sloppy = by_text["sloppy,"]
    assert sloppy.key == "sloppy"
    assert sloppy.k == 2
    assert by_text["top be"].key == "be"


def test_rhyme_shorter_points_at_the_last_word_alone():
    lines = map_lines(LINES)
    cands = rhyme_candidates(lines, "s", D)
    by_text = {c.text: c for c in cands}
    two = by_text["it's sloppy,"]
    assert two.shorter == by_text["sloppy,"].id
    assert by_text["sloppy,"].shorter is None
    # "be" alone is a function word inside... here it ends the line stressed, so it is a candidate
    assert by_text["top be"].shorter == by_text["be"].id


def test_sound_candidates_start_on_content_words():
    lines = map_lines(LINES)
    cands = sound_candidates(lines, "s", D)
    texts = [c.text for c in cands]
    assert "confidants" in texts and "confidence" in texts
    assert "confidants with" in texts
    assert "with confidence" in texts  # "with" is stressed in CMU, so it is a content word here
    assert "my" not in texts and "my flow" not in texts  # a function word never starts a sound span
    by_text = {c.text: c for c in cands}
    assert by_text["confidants with"].key == "confidants"
    assert by_text["confidants with"].shorter == by_text["confidants"].id
    assert by_text["confidants"].k == 3
    assert all(c.pos.word_count <= 2 for c in cands)


def test_spelling_candidates_are_single_content_words():
    lines = map_lines(LINES)
    cands = spelling_candidates(lines, "s", D)
    assert all(c.pos.word_count == 1 for c in cands)
    texts = [c.text for c in cands]
    assert "confidants" in texts and "my" not in texts
    assert all(c.shorter is None for c in cands)
