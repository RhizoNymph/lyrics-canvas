"""Spelling index: leading-letter lookup (docs/features/rhyme_map.md#prefix-indexes).

A sorted list of ``(spelling_letters(unit.text), unit_id)``, built once and read-only after, so
it is safe to share across worker threads. A query bisects to the entries starting with the
anchor's first ``min_prefix_letters`` letters and keeps those whose letters differ from the
anchor's (``front.spelling_match``). Ranked by shared letters desc, ``spelling_score`` desc, id: a
longer common prefix is the stronger idea, even when a short word is all prefix ("con" scores 1.0).
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterable
from dataclasses import dataclass

from app.services.phonetics.errors import RhymeQueryError
from app.services.phonetics.front import spelling_letters, spelling_match, spelling_prefix
from app.services.phonetics.types import Unit


@dataclass(frozen=True, slots=True)
class SpellingHit:
    unit_id: str
    shared: int  # common leading letters with the anchor
    score: float  # shared / min(len anchor letters, len unit letters)


class SpellingIndex:
    def __init__(self, units: Iterable[Unit]) -> None:
        self._units: dict[str, Unit] = {}
        for unit in units:
            self._units[unit.id] = unit
        self._entries: list[tuple[str, str]] = sorted(
            (letters, unit.id) for unit in self._units.values() if (letters := spelling_letters(unit.text))
        )

    def __len__(self) -> int:
        return len(self._units)

    def __contains__(self, unit_id: str) -> bool:
        return unit_id in self._units

    def get(self, unit_id: str) -> Unit | None:
        return self._units.get(unit_id)

    def query(
        self, text: str, min_prefix_letters: int, limit: int, exclude: frozenset[str] = frozenset()
    ) -> list[SpellingHit]:
        if min_prefix_letters < 1:
            raise RhymeQueryError(f"min_prefix_letters must be positive, got {min_prefix_letters}")
        if limit < 1:
            raise RhymeQueryError(f"limit must be positive, got {limit}")
        anchor = spelling_letters(text)
        if len(anchor) < min_prefix_letters:
            return []
        head = anchor[:min_prefix_letters]
        hits: list[SpellingHit] = []
        i = bisect_left(self._entries, (head,))
        while i < len(self._entries) and self._entries[i][0].startswith(head):
            letters, uid = self._entries[i]
            i += 1
            if uid in exclude or not spelling_match(anchor, letters, min_prefix_letters):
                continue
            shared = spelling_prefix(anchor, letters)
            hits.append(SpellingHit(unit_id=uid, shared=shared, score=shared / min(len(anchor), len(letters))))
        hits.sort(key=lambda h: (-h.shared, -h.score, h.unit_id))
        return hits[:limit]
