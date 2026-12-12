"""Rhyme map: the syllables of a few lines that rhyme (or share a prefix) with each other,
grouped and coloured (docs/features/rhyme_map.md#rhyme-map). Pure: engine types in, groups out."""

from app.services.phonetics.map.build import build_map
from app.services.phonetics.map.types import (
    CellRef,
    MapCandidate,
    MapCell,
    MapGroup,
    MapLine,
    MapMember,
    MapMode,
    RhymeMode,
    SoundMode,
    SpellingMode,
)

__all__ = [
    "CellRef",
    "MapCandidate",
    "MapCell",
    "MapGroup",
    "MapLine",
    "MapMember",
    "MapMode",
    "RhymeMode",
    "SoundMode",
    "SpellingMode",
    "build_map",
]
