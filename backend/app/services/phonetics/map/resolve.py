"""Clusters -> coloured groups, and cell-overlap resolution.

A cluster becomes a group by colouring each member's aligned syllables: the depth of a member is
the deepest match it has with another member (rhyme: the tail from the first aligned syllable to
the end of the span; sound: the leading syllables that score >= 0.8, at least the first). Members
whose words have no grid cells drop. Cohesion is the mean pairwise (unthresholded) score; a group
below ``min_score`` or in the loose band is not returned.

Overlap resolution: every grid cell belongs to at most one group. Groups are taken by
``(members * syllable_count desc, cohesion desc, first member position)``; a later group drops the
members whose cells are taken and is refitted (``refit``) or discarded below 2 members. So the
longer (multi-syllable) reading of the same cells wins over a 1-syllable one.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from itertools import combinations

from app.services.phonetics.map.cells import lead_cells, tail_cells
from app.services.phonetics.map.labels import rhyme_label, sound_label
from app.services.phonetics.map.pairs import PairGraph
from app.services.phonetics.map.types import MapGroup, MapLine, MapMember, RhymeMode, SoundMode
from app.services.rhyme_order import band_of

Refit = Callable[[MapGroup, tuple[MapMember, ...]], MapGroup | None]


def fit_group(
    indices: Sequence[int], graph: PairGraph, lines: Mapping[int, MapLine], mode: RhymeMode | SoundMode
) -> MapGroup | None:
    """The group of the given candidates (None when < 2 members keep cells, or it is too weak)."""
    cands = graph.cands
    colour = tail_cells if isinstance(mode, RhymeMode) else lead_cells
    kept: list[int] = []
    members: dict[int, MapMember] = {}
    for i in sorted(indices, key=lambda x: (cands[x].pos, x)):
        depth = max((graph.pair(i, j).depth for j in indices if j != i), default=1)
        cells = colour(lines[cands[i].pos.line_index], cands[i], depth)
        if cells:
            kept.append(i)
            members[i] = MapMember(pos=cands[i].pos, text=cands[i].text, cells=cells)
    if len(kept) < 2:
        return None
    pairs = list(combinations(kept, 2))
    cohesion = sum(graph.raw(i, j) for i, j in pairs) / len(pairs)
    band = band_of(cohesion)
    if cohesion < mode.min_score or band == "loose":
        return None
    means = {i: sum(graph.raw(i, j) for j in kept if j != i) / (len(kept) - 1) for i in kept}
    medoid = min(kept, key=lambda i: (-means[i], cands[i].pos, i))
    depth = len(members[medoid].cells)
    unit = cands[medoid].unit
    label = rhyme_label(unit, depth) if isinstance(mode, RhymeMode) else sound_label(unit, depth)
    return MapGroup(label=label, members=tuple(members[i] for i in kept), cohesion=round(cohesion, 4), band=band)


def refit_with(graph: PairGraph, lines: Mapping[int, MapLine], mode: RhymeMode | SoundMode) -> Refit:
    by_pos = {c.pos: c.id for c in graph.cands}

    def refit(group: MapGroup, members: tuple[MapMember, ...]) -> MapGroup | None:
        return fit_group([by_pos[m.pos] for m in members], graph, lines, mode)

    return refit


def _priority(group: MapGroup) -> tuple:
    return (-len(group.members) * group.syllable_count, -group.cohesion, group.first)


def resolve_overlaps(groups: Sequence[MapGroup], refit: Refit) -> list[MapGroup]:
    taken: set[tuple[int, int]] = set()
    kept: list[MapGroup] = []
    for group in sorted(groups, key=_priority):
        free = tuple(
            m for m in group.members if not any((m.line_index, c.cell_index) in taken for c in m.cells)
        )
        if len(free) < 2:
            continue
        if len(free) < len(group.members):
            refitted = refit(group, free)
            if refitted is None:
                continue
            group = refitted
        for m in group.members:
            taken.update((m.line_index, c.cell_index) for c in m.cells)
        kept.append(group)
    return kept
