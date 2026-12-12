"""Frozen types of the rhyme map engine (docs/features/rhyme_map.md#rhyme-map).

The engine reads the selected lines (engine words, words as written, grid cells) and a mode, and
returns coloured groups. Every syllable it colours is a grid cell of its line, named by
``CellRef``; the service turns groups into the wire models.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.schemas.rhyme_map import MAP_MIN_SCORE, MapBand
from app.schemas.rhyme import DEFAULT_PREFIX_LETTERS, MAX_PREFIX_LETTERS, MIN_PREFIX_LETTERS
from app.services.phonetics.front import DEFAULT_FRONT_WEIGHTS, FrontWeights
from app.services.phonetics.pattern.types import LineWords, SpanPos
from app.services.phonetics.score import DEFAULT_WEIGHTS, ScoreWeights
from app.services.phonetics.types import Unit


@dataclass(frozen=True, slots=True)
class MapCell:
    """One grid cell of a line. ``word_index`` is None for rests and anonymous cells."""

    word_index: int | None
    text: str = ""


@dataclass(frozen=True, slots=True)
class MapLine:
    """One selected line: engine words (stored pronunciations, dialect not applied), the words as
    written (``tokens[i]`` is word ``i``) and the grid cells the response sends for the line."""

    words: LineWords
    tokens: tuple[str, ...]
    cells: tuple[MapCell, ...]

    @property
    def line_index(self) -> int:
        return self.words.line_index

    def display(self, start: int, end: int) -> str:
        if len(self.tokens) == len(self.words.words):
            return " ".join(self.tokens[start:end])
        return " ".join(w.word for w in self.words.words[start:end])

    def token(self, word_index: int) -> str:
        if len(self.tokens) == len(self.words.words):
            return self.tokens[word_index]
        return self.words.words[word_index].word


def _check_min_score(min_score: float) -> None:
    if not 0.0 <= min_score <= 1.0:
        raise ValueError(f"min_score must be in 0..1, got {min_score}")


@dataclass(frozen=True, slots=True)
class RhymeMode:
    """Spans that rhyme (``score.score`` over the stressed tails)."""

    min_score: float = MAP_MIN_SCORE
    weights: ScoreWeights = DEFAULT_WEIGHTS

    def __post_init__(self) -> None:
        _check_min_score(self.min_score)


@dataclass(frozen=True, slots=True)
class SoundMode:
    """Words (and 2-word spans) that share a front by sound (``front.front_score``)."""

    min_score: float = MAP_MIN_SCORE
    weights: FrontWeights = DEFAULT_FRONT_WEIGHTS

    def __post_init__(self) -> None:
        _check_min_score(self.min_score)


@dataclass(frozen=True, slots=True)
class SpellingMode:
    """Words that share at least ``min_prefix_letters`` leading letters."""

    min_prefix_letters: int = DEFAULT_PREFIX_LETTERS

    def __post_init__(self) -> None:
        if not MIN_PREFIX_LETTERS <= self.min_prefix_letters <= MAX_PREFIX_LETTERS:
            raise ValueError(
                f"min_prefix_letters must be in {MIN_PREFIX_LETTERS}..{MAX_PREFIX_LETTERS}, got {self.min_prefix_letters}"
            )


MapMode = RhymeMode | SoundMode | SpellingMode


@dataclass(frozen=True, slots=True, order=True)
class CellRef:
    """A grid cell to colour: ``cell_index`` into the line's cells (rests count), the word it
    belongs to (words only) and its position among that word's cells."""

    cell_index: int
    word_index: int
    syllable_index: int


@dataclass(frozen=True, slots=True)
class MapCandidate:
    """A span that may join a group. ``key`` is the word a repeat is judged by (the last word for
    rhyme, the first for prefixes): two members never share it. ``shorter`` is the candidate made
    of the key word alone when this is a 2-word span and that word is a candidate itself."""

    id: int
    pos: SpanPos
    unit: Unit
    text: str
    key: str
    k: int
    shorter: int | None = None


@dataclass(frozen=True, slots=True)
class MapMember:
    pos: SpanPos
    text: str
    cells: tuple[CellRef, ...]  # left to right, >= 1
    prefix_letters: int | None = None  # spelling mode

    @property
    def line_index(self) -> int:
        return self.pos.line_index


@dataclass(frozen=True, slots=True)
class MapGroup:
    """Members in reading order (line, then word_start); every cell in at most one group."""

    label: str
    members: tuple[MapMember, ...]
    cohesion: float
    band: MapBand

    @property
    def syllable_count(self) -> int:
        return max(len(m.cells) for m in self.members)

    @property
    def lines_covered(self) -> int:
        return len({m.line_index for m in self.members})

    @property
    def first(self) -> SpanPos:
        return self.members[0].pos
