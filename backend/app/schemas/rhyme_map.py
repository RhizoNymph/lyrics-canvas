"""Request/response models for POST /api/nlp/rhyme-map (docs/features/rhyme_map.md#rhyme-map;
mirrored by frontend/src/types/rhymeMap.ts and android core/model RhymeMap.kt).

Range rules that need the snippet (lines in range, at least one line with words) are checked by
the service and raised as ``map_range_invalid``; the models only check what the request alone can
tell.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.rhyme import DialectMapModel, MatchKind, MatchOptions, PrefixMode, ScoreWeightsModel
from app.schemas.rhyme_pattern import PatternLineModel, SpanRef

MAX_MAP_LINES = 16
MAX_MAP_GROUPS = 24
MAP_MIN_SCORE = 0.75

# loose groups are never returned
MapBand = Literal["perfect", "strong", "near"]
MapErrorCode = Literal["map_range_invalid"]


class RhymeMapRequest(MatchOptions):
    """A consecutive range ``[line_start, line_end)`` of one snippet's lines: 1..16 lines, at least
    one with words. A single line is valid (internal rhymes)."""

    canvas_id: str = Field(min_length=1)
    snippet_id: str = Field(min_length=1)
    line_start: int = Field(ge=0)
    line_end: int = Field(ge=0)  # exclusive; checked against line_start by the service (map_range_invalid)
    # rhyme and sound-prefix modes; spelling uses min_prefix_letters only
    min_score: float = Field(MAP_MIN_SCORE, ge=0.3, le=1.0)
    weights: ScoreWeightsModel | None = None
    dialect: DialectMapModel | None = None


class MapSyllableRef(BaseModel):
    """One grid syllable cell to colour."""

    cell_index: int = Field(ge=0)  # index into that line's grid_line.cells (rest cells count)
    word_index: int = Field(ge=0)  # words only (rests excluded), as PatternWordModel.word_index
    syllable_index: int = Field(ge=0)  # within the word


class MapMemberModel(SpanRef):
    text: str
    syllables: list[MapSyllableRef] = Field(min_length=1)  # the cells to colour, left to right
    prefix_letters: int | None = None  # spelling mode: shared leading letters


class MapGroupModel(BaseModel):
    id: str  # "g0", "g1", ... in response order
    colour: int = Field(ge=0, le=MAX_MAP_GROUPS - 1)  # = position in response order
    # rhyme: rhyme key of the medoid joined by "-"; sound: first syllables; spelling: shared letters
    label: str
    members: list[MapMemberModel] = Field(min_length=2)  # reading order (line, then word_start)
    cohesion: float  # mean pairwise score
    band: MapBand  # band_of(cohesion)
    syllable_count: int = Field(ge=1)  # syllables coloured per member (max over members)
    lines_covered: int = Field(ge=1)  # distinct line_index among members


class RhymeMapResponse(BaseModel):
    lines: list[PatternLineModel]  # same model as pattern detect (words + grid_line)
    groups: list[MapGroupModel] = Field(max_length=MAX_MAP_GROUPS)
    match: MatchKind
    prefix_mode: PrefixMode
    elapsed_ms: float


class RhymeMapErrorBody(BaseModel):
    error: MapErrorCode
    message: str


class RhymeMapErrorResponse(BaseModel):
    """422 ``detail`` when the range has 0 or more than 16 lines, or no line with words."""

    detail: RhymeMapErrorBody
