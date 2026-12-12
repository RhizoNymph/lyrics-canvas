"""Grid cell mapping: words to cells, tail / lead syllables, spelling prefix cells."""

from app.services.phonetics.dialect import DEFAULT_DIALECT_MAP
from app.services.phonetics.map.cells import lead_cells, spelling_cells, tail_cells, word_cells
from app.services.phonetics.map.candidates import rhyme_candidates
from app.services.phonetics.map.types import CellRef, MapCell, MapLine
from app.services.phonetics.pattern.types import LineWords
from app.services.phonetics.types import PronunciationSource, Syllable, WordPronunciation

from .helpers import map_lines


def _candidate(lines, text):
    return next(c for c in rhyme_candidates(lines, "s", DEFAULT_DIALECT_MAP) if c.text == text)


def test_word_cells_skip_rests():
    [line] = map_lines(["copy _ sloppy"])
    cells = word_cells(line)
    assert cells == {0: (0, 1), 1: (3, 4)}  # cell 2 is the rest


def test_tail_cells_count_rests_in_cell_index():
    lines = map_lines(["copy _ sloppy"])
    sloppy = _candidate(lines, "sloppy")
    assert tail_cells(lines[0], sloppy, 2) == (CellRef(3, 1, 0), CellRef(4, 1, 1))
    assert tail_cells(lines[0], sloppy, 1) == (CellRef(4, 1, 1),)


def test_tail_cells_of_two_word_span_cross_words():
    lines = map_lines(["we never top be"])
    span = _candidate(lines, "top be")
    assert tail_cells(lines[0], span, 2) == (CellRef(3, 2, 0), CellRef(4, 3, 0))


def test_lead_cells_from_the_first_syllable():
    lines = map_lines(["confidence"])
    span = _candidate(lines, "confidence")
    assert lead_cells(lines[0], span, 2) == (CellRef(0, 0, 0), CellRef(1, 0, 1))
    assert lead_cells(lines[0], span, 1) == (CellRef(0, 0, 0),)


def _syl(nucleus: str, stress: int = 1) -> Syllable:
    return Syllable(onset=("F",), nucleus=nucleus, coda=(), stress=stress)  # type: ignore[arg-type]


def _one_cell_line() -> MapLine:
    word = WordPronunciation("fire", (_syl("AY"), _syl("ER", 0)), PronunciationSource.cmudict)
    return MapLine(words=LineWords(0, (word,)), tokens=("fire",), cells=(MapCell(0, "fire"),))


def test_more_syllables_than_cells_clamp_and_dedupe():
    line = _one_cell_line()
    [span] = [c for c in rhyme_candidates([line], "s", DEFAULT_DIALECT_MAP)]
    assert tail_cells(line, span, 2) == (CellRef(0, 0, 0),)
    assert lead_cells(line, span, 2) == (CellRef(0, 0, 0),)


def test_word_without_cells_has_no_cells():
    word = WordPronunciation("fire", (_syl("AY"),), PronunciationSource.cmudict)
    line = MapLine(words=LineWords(0, (word,)), tokens=("fire",), cells=())
    [span] = rhyme_candidates([line], "s", DEFAULT_DIALECT_MAP)
    assert tail_cells(line, span, 1) == ()


def test_spelling_cells_follow_syllable_text_lengths():
    [line] = map_lines(["confidence"])
    texts = [c.text for c in line.cells]
    assert "".join(texts).lower() == "confidence"
    first = len(texts[0])
    assert spelling_cells(line, 0, 1) == (CellRef(0, 0, 0),)
    assert spelling_cells(line, 0, first) == (CellRef(0, 0, 0),)
    assert spelling_cells(line, 0, first + 1) == (CellRef(0, 0, 0), CellRef(1, 0, 1))
    assert len(spelling_cells(line, 0, 10)) == len(texts)


def test_spelling_cells_fall_back_to_first_cell():
    word = WordPronunciation("fire", (_syl("AY"), _syl("ER", 0)), PronunciationSource.cmudict)
    line = MapLine(words=LineWords(0, (word,)), tokens=("fire",), cells=(MapCell(0, ""), MapCell(0, "")))
    assert spelling_cells(line, 0, 3) == (CellRef(0, 0, 0),)
