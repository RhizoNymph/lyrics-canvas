"""Rhyme map: colour the syllables that rhyme (or share a prefix) across 1..16 lines of one
snippet (docs/features/rhyme_map.md#rhyme-map).

Entry point ``rhyme_map``. The snippet and range load as in rhyme patterns (the canvas must be the
caller's, the snippet the caller's and placed on it); the groups come from the pure engine in
``app/services/phonetics/map``. Data access goes through ``PatternRepository``.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

from app.schemas.rhyme import RhymeGridLineModel
from app.schemas.rhyme_map import (
    MAX_MAP_LINES,
    MapGroupModel,
    MapMemberModel,
    MapSyllableRef,
    RhymeMapRequest,
    RhymeMapResponse,
)
from app.services.phonetics.front import DEFAULT_FRONT_WEIGHTS
from app.services.phonetics.map import (
    MapCell,
    MapGroup,
    MapLine,
    MapMode,
    RhymeMode,
    SoundMode,
    SpellingMode,
    build_map,
)
from app.services.phonetics.score import DEFAULT_WEIGHTS
from app.services.phonetics_service import split_lines
from app.services.rhyme_pattern.models import line_model
from app.services.rhyme_pattern.resolve import PatternLine, pattern_line
from app.services.rhyme_pattern_service import PatternRepository
from app.services.rhyme_suggest_service import (
    CanvasNotFoundError,
    SnippetNotFoundError,
    SnippetRecord,
    resolve_dialect,
    resolve_weights,
    snippet_phonetics,
)

logger = logging.getLogger(__name__)


class MapErrorCode(StrEnum):
    range_invalid = "map_range_invalid"


class RhymeMapError(Exception):
    """Typed rhyme map errors: 422 with ``detail = {"error": <code>, "message": <text>}``
    (mapped in ``app/api/nlp.py``)."""

    code: ClassVar[MapErrorCode]
    status: ClassVar[int] = 422

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class MapRangeInvalidError(RhymeMapError):
    """The range is empty, outside the snippet, longer than 16 lines, or has no line with words."""

    code = MapErrorCode.range_invalid


@dataclass(frozen=True, slots=True)
class MapRange:
    record: SnippetRecord
    lines: tuple[PatternLine, ...]  # every line of [line_start, line_end)

    @property
    def word_lines(self) -> int:
        return sum(1 for line in self.lines if line.words.words)


def resolve_map_range(record: SnippetRecord, line_start: int, line_end: int) -> MapRange:
    """Lines ``[line_start, line_end)`` of the snippet: 1..16 lines inside it, at least one with words."""
    if line_end <= line_start:
        raise MapRangeInvalidError(f"line_end {line_end} must be greater than line_start {line_start}")
    if line_end - line_start > MAX_MAP_LINES:
        raise MapRangeInvalidError(f"at most {MAX_MAP_LINES} lines, got {line_end - line_start}")
    phonetics = snippet_phonetics(record)
    if line_end > len(phonetics.lines):
        raise MapRangeInvalidError(
            f"lines {line_start}-{line_end} are outside snippet {record.id}, which has {len(phonetics.lines)} lines"
        )
    raw_lines = split_lines(record.raw_text)
    rng = MapRange(record, tuple(pattern_line(record, line, raw_lines) for line in phonetics.lines[line_start:line_end]))
    if rng.word_lines == 0:
        raise MapRangeInvalidError(f"lines {line_start}-{line_end} have no words")
    return rng


def mode_of(req: RhymeMapRequest) -> MapMode:
    """The engine mode of the request; ``weights`` apply to rhyme mode only (sound uses the front
    scorer's default weights)."""
    match (req.match, req.prefix_mode):
        case ("rhyme", _):
            return RhymeMode(min_score=req.min_score, weights=resolve_weights(req) or DEFAULT_WEIGHTS)
        case ("prefix", "sound"):
            return SoundMode(min_score=req.min_score, weights=DEFAULT_FRONT_WEIGHTS)
        case ("prefix", "spelling"):
            return SpellingMode(min_prefix_letters=req.min_prefix_letters)
    raise ValueError(f"unknown match options {req.match!r} / {req.prefix_mode!r}")


def map_line(line: PatternLine, grid: RhymeGridLineModel) -> MapLine:
    """The engine's view of a line, over the grid cells the response sends for it."""
    return MapLine(
        words=line.words,
        tokens=line.tokens,
        cells=tuple(
            MapCell(None if cell.rest else cell.word_index, cell.syllable or "") for cell in grid.cells
        ),
    )


def group_model(position: int, group: MapGroup) -> MapGroupModel:
    return MapGroupModel(
        id=f"g{position}",
        colour=position,
        label=group.label,
        members=[
            MapMemberModel(
                line_index=m.pos.line_index,
                word_start=m.pos.word_start,
                word_end=m.pos.word_end,
                text=m.text,
                syllables=[
                    MapSyllableRef(cell_index=c.cell_index, word_index=c.word_index, syllable_index=c.syllable_index)
                    for c in m.cells
                ],
                prefix_letters=m.prefix_letters,
            )
            for m in group.members
        ],
        cohesion=group.cohesion,
        band=group.band,
        syllable_count=group.syllable_count,
        lines_covered=group.lines_covered,
    )


async def _load(req: RhymeMapRequest, user_id: str, repo: PatternRepository) -> SnippetRecord:
    if not await repo.canvas_owned(req.canvas_id, user_id):
        raise CanvasNotFoundError(f"canvas {req.canvas_id} not found")
    record = await repo.snippet(req.snippet_id, user_id)
    if record is None or not await repo.snippet_on_canvas(req.snippet_id, req.canvas_id, user_id):
        raise SnippetNotFoundError(f"snippet {req.snippet_id} not found on canvas {req.canvas_id}")
    return record


async def rhyme_map(req: RhymeMapRequest, user_id: str, repo: PatternRepository) -> RhymeMapResponse:
    started = time.perf_counter()
    record = await _load(req, user_id, repo)
    dialect = resolve_dialect(req)
    mode = mode_of(req)
    rng = resolve_map_range(record, req.line_start, req.line_end)
    line_models = [line_model(line) for line in rng.lines]
    lines = [map_line(line, model.grid_line) for line, model in zip(rng.lines, line_models)]
    groups = await asyncio.to_thread(build_map, lines, mode, snippet_id=record.id, dialect=dialect)
    response = RhymeMapResponse(
        lines=line_models,
        groups=[group_model(i, g) for i, g in enumerate(groups)],
        match=req.match,
        prefix_mode=req.prefix_mode,
        elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
    )
    logger.info(
        "rhyme_map snippet=%s lines=%d word_lines=%d match=%s prefix_mode=%s min_score=%.2f min_prefix_letters=%d "
        "groups=%d members=%d elapsed_ms=%.1f",
        record.id, len(rng.lines), rng.word_lines, req.match, req.prefix_mode, req.min_score, req.min_prefix_letters,
        len(groups), sum(len(g.members) for g in groups), response.elapsed_ms,
    )
    return response
