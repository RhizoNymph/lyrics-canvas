"""Engine syllables -> grid cells of the line.

A line's grid cells carry ``word_index`` (rests and anonymous cells do not count). Syllable ``s``
of a word normally is the word's ``s``-th cell; when the stored pronunciation and the grid
disagree on a word's syllable count, rhyme tails map right-aligned (the last syllable is the last
cell) and prefixes left-aligned, clamped to the word's cells; repeats are dropped.
"""

from __future__ import annotations

from app.services.phonetics.front import spelling_letters
from app.services.phonetics.map.types import CellRef, MapCandidate, MapLine


def word_cells(line: MapLine) -> dict[int, tuple[int, ...]]:
    """Cell indexes of every word, left to right."""
    found: dict[int, list[int]] = {}
    for i, cell in enumerate(line.cells):
        if cell.word_index is not None:
            found.setdefault(cell.word_index, []).append(i)
    return {w: tuple(cells) for w, cells in found.items()}


def _layout(candidate: MapCandidate) -> list[tuple[int, int, int]]:
    """``(word_index in line, syllable within word, syllables of the word)`` per span syllable."""
    layout: list[tuple[int, int, int]] = []
    for offset, word in enumerate(candidate.unit.effective_pronunciation.words):
        n = len(word.syllables)
        layout.extend((candidate.pos.word_start + offset, s, n) for s in range(n))
    return layout


def _cells(line: MapLine, picked: list[tuple[int, int, int]], *, right_aligned: bool) -> tuple[CellRef, ...]:
    by_word = word_cells(line)
    refs: list[CellRef] = []
    seen: set[int] = set()
    for word, syllable, count in picked:
        cells = by_word.get(word)
        if not cells:
            continue
        position = len(cells) - (count - syllable) if right_aligned else syllable
        position = max(0, min(len(cells) - 1, position))
        cell = cells[position]
        if cell not in seen:
            seen.add(cell)
            refs.append(CellRef(cell_index=cell, word_index=word, syllable_index=position))
    return tuple(sorted(refs))


def tail_cells(line: MapLine, candidate: MapCandidate, depth: int) -> tuple[CellRef, ...]:
    """The cells of the span's last ``depth`` syllables (a rhyme's aligned tail)."""
    layout = _layout(candidate)
    return _cells(line, layout[len(layout) - depth :] if depth > 0 else [], right_aligned=True)


def lead_cells(line: MapLine, candidate: MapCandidate, depth: int) -> tuple[CellRef, ...]:
    """The cells of the span's first ``depth`` syllables (a shared front)."""
    return _cells(line, _layout(candidate)[: max(0, depth)], right_aligned=False)


def spelling_cells(line: MapLine, word_index: int, letters: int) -> tuple[CellRef, ...]:
    """Every cell of the word holding any of its first ``letters`` letters, by the letters of each
    cell's syllable text; the first cell when the cells carry no letters."""
    cells = word_cells(line).get(word_index, ())
    if not cells:
        return ()
    refs: list[CellRef] = []
    start = 0
    for position, cell in enumerate(cells):
        size = len(spelling_letters(line.cells[cell].text))
        if size and start < letters:
            refs.append(CellRef(cell_index=cell, word_index=word_index, syllable_index=position))
        start += size
    return tuple(refs) or (CellRef(cell_index=cells[0], word_index=word_index, syllable_index=0),)
