"""Response order of groups: lines covered desc, members desc, cohesion desc, first member
position; at most ``MAX_MAP_GROUPS``."""

from __future__ import annotations

from collections.abc import Sequence

from app.schemas.rhyme_map import MAX_MAP_GROUPS
from app.services.phonetics.map.types import MapGroup


def order_groups(groups: Sequence[MapGroup]) -> tuple[MapGroup, ...]:
    ordered = sorted(groups, key=lambda g: (-g.lines_covered, -len(g.members), -g.cohesion, g.first, g.label))
    return tuple(ordered[:MAX_MAP_GROUPS])
