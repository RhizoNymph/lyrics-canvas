"""Spelling prefix groups: words sharing at least ``min_prefix_letters`` leading letters.

Greedy, longest prefix first: for ``L`` from the longest word down to ``min_prefix_letters``, the
words not yet grouped are bucketed by their first ``L`` letters (``front.spelling_letters``); a
bucket with two or more different words becomes a group (buckets in reading order). A repeated word
joins once (its first occurrence); its repeats are used up with it. Each member colours the cells
holding its first ``L`` letters. Cohesion is the mean pairwise ``spelling_score``; the band is
``band_of(cohesion)`` raised to at least "near" (meeting ``min_prefix_letters`` is the spelling
threshold).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import combinations

from app.services.phonetics.front import spelling_letters, spelling_score
from app.services.phonetics.map.cells import spelling_cells
from app.services.phonetics.map.types import MapCandidate, MapGroup, MapLine, MapMember, SpellingMode
from app.services.rhyme_order import band_of
from app.schemas.rhyme_map import MapBand


def spelling_band(cohesion: float) -> MapBand:
    band = band_of(cohesion)
    return "near" if band == "loose" else band


def spelling_groups(
    cands: Sequence[MapCandidate], lines: Sequence[MapLine], mode: SpellingMode
) -> list[MapGroup]:
    by_line: Mapping[int, MapLine] = {line.line_index: line for line in lines}
    letters = {c.id: spelling_letters(c.text) for c in cands}
    open_ids = [c.id for c in sorted(cands, key=lambda c: (c.pos, c.id)) if len(letters[c.id]) >= mode.min_prefix_letters]
    used: set[int] = set()
    groups: list[MapGroup] = []
    longest = max((len(letters[i]) for i in open_ids), default=0)
    for size in range(longest, mode.min_prefix_letters - 1, -1):
        buckets: dict[str, list[int]] = {}
        for i in open_ids:
            if i not in used and len(letters[i]) >= size:
                buckets.setdefault(letters[i][:size], []).append(i)
        for prefix, ids in buckets.items():  # dicts keep insertion (reading) order
            firsts: dict[str, int] = {}
            for i in ids:
                firsts.setdefault(letters[i], i)
            if len(firsts) < 2:
                continue
            group = _group(prefix, list(firsts.values()), cands, by_line)
            used.update(ids)
            if group is not None:
                groups.append(group)
    return groups


def _group(
    prefix: str, ids: list[int], cands: Sequence[MapCandidate], lines: Mapping[int, MapLine]
) -> MapGroup | None:
    members: list[MapMember] = []
    kept: list[int] = []
    for i in ids:
        c = cands[i]
        cells = spelling_cells(lines[c.pos.line_index], c.pos.word_start, len(prefix))
        if cells:
            kept.append(i)
            members.append(MapMember(pos=c.pos, text=c.text, cells=cells, prefix_letters=len(prefix)))
    if len(members) < 2:
        return None
    pairs = list(combinations(kept, 2))
    cohesion = round(sum(spelling_score(cands[a].text, cands[b].text) for a, b in pairs) / len(pairs), 4)
    return MapGroup(label=prefix, members=tuple(members), cohesion=cohesion, band=spelling_band(cohesion))
