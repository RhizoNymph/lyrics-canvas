"""Shared helpers for the rhyme map tests: lines from text the way the service reads them."""

from __future__ import annotations

from collections.abc import Sequence

from app.services.nlp.syllabifier import syllabify_text
from app.services.phonetics.map.types import MapCell, MapGroup, MapLine
from app.services.phonetics.pattern.types import LineWords
from app.services.phonetics_service import compute_snippet_phonetics, word_from_model
from app.services.rest_marks import word_tokens


def map_lines(lines: Sequence[str]) -> list[MapLine]:
    text = "\n".join(lines)
    grid = syllabify_text(text)
    phonetics = compute_snippet_phonetics(text, grid, None)
    result: list[MapLine] = []
    for line in phonetics.lines:
        cells = grid["lines"][line.line_index]["cells"]
        result.append(
            MapLine(
                words=LineWords(line.line_index, tuple(word_from_model(w) for w in line.words)),
                tokens=word_tokens(lines[line.line_index]),
                cells=tuple(
                    MapCell(None if c.get("rest") else c.get("word_index"), str(c.get("syllable") or "")) for c in cells
                ),
            )
        )
    return result


def member_texts(group: MapGroup) -> list[str]:
    return [m.text for m in group.members]


def find_group(groups: Sequence[MapGroup], text: str) -> MapGroup | None:
    for group in groups:
        if any(m.text == text for m in group.members):
            return group
    return None


def assert_map_invariants(groups: Sequence[MapGroup], key=None) -> None:
    """Every cell in at most one group; >= 2 members in reading order; members never overlap."""
    seen: set[tuple[int, int]] = set()
    for group in groups:
        assert len(group.members) >= 2
        assert group.band in ("perfect", "strong", "near")
        positions = [m.pos for m in group.members]
        assert positions == sorted(positions), "members not in reading order"
        for i, a in enumerate(positions):
            for b in positions[i + 1 :]:
                assert not a.overlaps(b)
        for member in group.members:
            assert member.cells, "member without cells"
            for cell in member.cells:
                where = (member.line_index, cell.cell_index)
                assert where not in seen, f"cell {where} in two groups"
                seen.add(where)
            assert list(member.cells) == sorted(member.cells, key=lambda c: c.cell_index)
        if key is not None:
            keys = [key(m.text) for m in group.members]
            assert len(keys) == len(set(keys)), f"repeated word in {keys}"
