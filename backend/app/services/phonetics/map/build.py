"""The rhyme map of a few lines: candidates -> pair graph -> clusters -> groups -> overlap
resolution -> response order (docs/features/rhyme_map.md#algorithm)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from app.services.phonetics.dialect import DialectMap
from app.services.phonetics.map.candidates import rhyme_candidates, sound_candidates, spelling_candidates
from app.services.phonetics.map.cluster import average_linkage
from app.services.phonetics.map.order import order_groups
from app.services.phonetics.map.pairs import PairGraph, rhyme_graph, sound_graph
from app.services.phonetics.map.resolve import fit_group, refit_with, resolve_overlaps
from app.services.phonetics.map.spelling import spelling_groups
from app.services.phonetics.map.types import MapGroup, MapLine, MapMode, RhymeMode, SoundMode, SpellingMode


def _phonetic_groups(graph: PairGraph, lines: Sequence[MapLine], mode: RhymeMode | SoundMode) -> list[MapGroup]:
    # only candidates with at least one edge can join a group; cluster those
    linked = sorted({i for pair in graph.edges() for i in pair})
    if len(linked) < 2:
        return []
    similarity = graph.similarity()[np.ix_(linked, linked)]
    cannot = graph.conflicts[np.ix_(linked, linked)]
    by_line = {line.line_index: line for line in lines}
    groups: list[MapGroup] = []
    for cluster in average_linkage(similarity, cannot, mode.min_score):
        group = fit_group([linked[i] for i in cluster], graph, by_line, mode)
        if group is not None:
            groups.append(group)
    return resolve_overlaps(groups, refit_with(graph, by_line, mode))


def build_map(lines: Sequence[MapLine], mode: MapMode, *, snippet_id: str, dialect: DialectMap) -> tuple[MapGroup, ...]:
    """Coloured groups of the lines, in response order (at most ``MAX_MAP_GROUPS``)."""
    match mode:
        case RhymeMode():
            graph = rhyme_graph(rhyme_candidates(lines, snippet_id, dialect), mode)
            groups = _phonetic_groups(graph, lines, mode)
        case SoundMode():
            graph = sound_graph(sound_candidates(lines, snippet_id, dialect), mode)
            groups = _phonetic_groups(graph, lines, mode)
        case SpellingMode():
            groups = spelling_groups(spelling_candidates(lines, snippet_id, dialect), lines, mode)
    return order_groups(groups)
