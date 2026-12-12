"""Group labels: rhyme = the medoid's rhyme key over its coloured tail, sound = the medoid's
coloured leading syllables (the deepest one without its coda), phones joined by "-"."""

from __future__ import annotations

from app.services.phonetics.types import Unit
from app.services.phonetics.units import tail_key


def rhyme_label(unit: Unit, depth: int) -> str:
    syllables = unit.effective_pronunciation.syllables
    depth = max(1, min(depth, len(syllables)))
    return "-".join(tail_key(syllables, depth))


def sound_label(unit: Unit, depth: int) -> str:
    syllables = unit.effective_pronunciation.syllables
    depth = max(1, min(depth, len(syllables)))
    phones: list[str] = []
    for i, s in enumerate(syllables[:depth]):
        phones.extend(s.onset)
        phones.append(s.nucleus)
        if i < depth - 1:
            phones.extend(s.coda)
    return "-".join(phones)
