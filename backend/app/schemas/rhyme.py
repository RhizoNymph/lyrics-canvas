"""Request/response models for POST /api/nlp/rhyme-suggest (mirrored in frontend/src/types/rhyme.ts)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.rhyme_order import Band, OrderName
from app.services.rhythm_fit.types import RhythmUnavailableReason

SourceName = Literal["notes", "dictionary"]
# Prefix vs rhyme matching (docs/features/rhyme_map.md#match-options)
MatchKind = Literal["rhyme", "prefix"]
PrefixMode = Literal["sound", "spelling"]
MIN_PREFIX_LETTERS = 2
MAX_PREFIX_LETTERS = 8
DEFAULT_PREFIX_LETTERS = 3
ProvenanceName = Literal["note", "dictionary", "datamuse", "generated"]
STRESS_PATTERN = r"^[012]+$"


class SnippetAnchor(BaseModel):
    """A snippet line, or a word range of it (``word_end`` exclusive; None = to the end of the line)."""

    kind: Literal["snippet"]
    snippet_id: str = Field(min_length=1)
    line_index: int | None = None  # None = last non-empty line
    word_start: int | None = Field(None, ge=0)
    word_end: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def _range_is_ordered(self) -> "SnippetAnchor":
        if self.word_start is not None and self.word_end is not None and self.word_start >= self.word_end:
            raise ValueError("word_start must be less than word_end")
        return self

    @property
    def has_range(self) -> bool:
        return self.word_start is not None or self.word_end is not None


class TextAnchor(BaseModel):
    kind: Literal["text"]
    text: str = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text anchor must not be blank")
        return value


Anchor = Annotated[SnippetAnchor | TextAnchor, Field(discriminator="kind")]


class Slot(BaseModel):
    syllable_count: int = Field(ge=1, le=64)
    stress: str = Field(pattern=STRESS_PATTERN)

    @model_validator(mode="after")
    def _lengths_agree(self) -> "Slot":
        if len(self.stress) != self.syllable_count:
            raise ValueError("slot stress length must equal syllable_count")
        return self


class ScoreWeightsModel(BaseModel):
    vowel: float = Field(1.0, ge=0)
    coda: float = Field(0.6, ge=0)
    onset: float = Field(0.25, ge=0)


class DialectRuleModel(BaseModel):
    kind: Literal["merge", "final_merge", "optional_final"]
    source: list[str] = Field(min_length=1)
    target: list[str] = Field(default_factory=list)


class DialectMapModel(BaseModel):
    rules: list[DialectRuleModel] = Field(default_factory=list)


class MatchOptions(BaseModel):
    """Flat match fields shared by rhyme-suggest, pattern suggest, word bank rhymes and rhyme-map.

    ``prefix_mode`` is ignored when ``match == "rhyme"``; ``min_prefix_letters`` only applies to
    ``prefix_mode == "spelling"``.
    """

    match: MatchKind = "rhyme"
    prefix_mode: PrefixMode = "sound"
    min_prefix_letters: int = Field(DEFAULT_PREFIX_LETTERS, ge=MIN_PREFIX_LETTERS, le=MAX_PREFIX_LETTERS)


class MatchEcho(BaseModel):
    """The match options as applied, echoed at the top level of a response.

    A default value is left off the wire (an absent ``match`` is "rhyme", an absent
    ``prefix_mode`` is "sound"), so rhyme responses keep their pre-prefix shape.
    """

    match: MatchKind = Field("rhyme", exclude_if=lambda v: v == "rhyme")
    prefix_mode: PrefixMode = Field("sound", exclude_if=lambda v: v == "sound")


class RhymeSuggestRequest(MatchOptions):
    canvas_id: str = Field(min_length=1)
    anchors: list[Anchor] = Field(min_length=1)
    context: list[Anchor] = Field(default_factory=list)
    slot: Slot | None = None
    k: int = Field(2, ge=1, le=4)
    min_score: float = Field(0.5, ge=0.0, le=1.0)
    sources: list[SourceName] = Field(default_factory=lambda: ["notes", "dictionary"], min_length=1)
    include_rare: bool = False
    exclude_ids: list[str] = Field(default_factory=list)
    limit: int = Field(40, ge=1, le=100)
    offset: int = Field(0, ge=0)
    weights: ScoreWeightsModel | None = None
    dialect: DialectMapModel | None = None
    # A tag expression (docs/features/tag_expressions.md): when set and non-empty, the notes source
    # only uses snippets whose type and tag names match. The dictionary source is never filtered.
    tag_filter: str | None = None
    # "rhyme": today's order; "meaning": score bands, by meaning similarity to the anchors within a
    # band (docs/features/rhyme_view.md#rhyme-then-meaning)
    order: OrderName = "rhyme"
    # "Fit rhythm" (docs/features/rhyme_rhythm_fit.md): when the first anchor is a snippet line or range
    # whose syllables are all placed in the snippet's score, keep only candidates with the slot's syllable
    # count and order by band, rhythm fit, then similarity or rhyme score
    rhythm_fit: bool = False


class RhymeSyllable(BaseModel):
    onset: list[str]
    nucleus: str
    coda: list[str]
    stress: Literal[0, 1, 2]


class RhymeGridCellModel(BaseModel):
    """A grid cell in a rhyme unit's ``grid_line``. Unlike the snippet ``GridCellModel`` it emits
    every field (unset ones as null), which is the rhyme-suggest wire shape the web client reads."""

    model_config = ConfigDict(extra="allow")

    syllable: str | None = None
    stress: int | None = None
    word_index: int | None = None
    rest: bool | None = None


class RhymeGridLineModel(BaseModel):
    cells: list[RhymeGridCellModel]
    syllable_count: int
    raw_text: str


class RhymeUnitModel(BaseModel):
    id: str
    text: str
    provenance: ProvenanceName
    ephemeral: bool
    syllable_count: int
    stress: str
    rhyme_key: list[str]
    syllables: list[RhymeSyllable]
    grid_line: RhymeGridLineModel
    snippet_id: str | None = None
    line_index: int | None = None
    word_offset: int | None = None
    word_end: int | None = None  # set only for word-range anchors (exclusive)
    tags: list[str] = Field(default_factory=list)


class SyllableAlignmentModel(BaseModel):
    cand_index: int | None
    anchor_index: int | None
    nucleus: float
    coda: float
    onset: float
    total: float


class RhymeCandidateModel(RhymeUnitModel):
    score: float
    match_depth: int
    best_anchor_id: str
    fits_slot: bool
    alignment: list[SyllableAlignmentModel]
    source: SourceName
    band: Band  # from score: perfect >= 0.95 > strong >= 0.85 > near >= 0.75 > loose
    similarity: float | None  # cosine to the meaning target (4 decimals); None unless meaning order was applied
    # shared leading letters; set only for match="prefix", prefix_mode="spelling" (omitted otherwise)
    prefix_letters: int | None = Field(None, exclude_if=lambda v: v is None)


class RhymeSuggestCandidateModel(RhymeCandidateModel):
    """A rhyme-suggest candidate (pattern candidates have no rhythm fit)."""

    rhythm_fit: float | None = None  # 0..1, 4 decimals; None unless rhythm_applied


class RhymeSuggestResponse(MatchEcho):
    anchors: list[RhymeUnitModel]
    candidates: list[RhymeSuggestCandidateModel]
    total: int
    elapsed_ms: float
    order_applied: OrderName  # "rhyme" when meaning was asked but the model is unavailable
    rhythm_applied: bool = False  # rhythm_fit was asked and the anchor slot has a rhythm
    rhythm_unavailable_reason: RhythmUnavailableReason | None = None  # set iff rhythm_fit asked and not applied
