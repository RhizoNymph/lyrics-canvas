"""Overlap resolution, member cells, labels and group order."""

from app.services.phonetics.map.order import order_groups
from app.services.phonetics.map.resolve import resolve_overlaps
from app.services.phonetics.map.types import CellRef, MapGroup, MapMember
from app.schemas.rhyme_map import MAX_MAP_GROUPS
from app.services.phonetics.pattern.types import SpanPos


def _member(line, start, cells, end=None):
    return MapMember(
        pos=SpanPos(line, start, start + 1 if end is None else end),
        text=f"w{line}.{start}",
        cells=tuple(CellRef(c, start, i) for i, c in enumerate(cells)),
    )


def _group(label, members, cohesion=0.9):
    return MapGroup(label=label, members=tuple(members), cohesion=cohesion, band="strong")


def test_bigger_group_keeps_shared_cells():
    big = _group("big", [_member(0, 0, [0, 1]), _member(1, 0, [0, 1]), _member(2, 0, [0, 1])])
    small = _group("small", [_member(0, 0, [1]), _member(3, 0, [0])])
    kept = resolve_overlaps([small, big], refit=lambda g, members: _group(g.label, members, g.cohesion))
    assert [g.label for g in kept] == ["big"]  # small lost (0, 1) and fell below 2 members


def test_later_group_drops_taken_members_and_survives():
    a = _group("a", [_member(0, 0, [0, 1]), _member(1, 0, [0, 1])])
    b = _group("b", [_member(0, 0, [1]), _member(2, 0, [0]), _member(3, 0, [0])])
    refits = []

    def refit(group, members):
        refits.append(group.label)
        return _group(group.label + "'", members, group.cohesion)

    kept = resolve_overlaps([a, b], refit=refit)
    assert [g.label for g in kept] == ["a", "b'"]
    assert [m.pos.line_index for m in kept[1].members] == [2, 3]
    assert refits == ["b"]


def test_multi_syllable_reading_wins_over_one_syllable():
    two = _group("two", [_member(0, 0, [0, 1]), _member(1, 0, [0, 1])], cohesion=0.8)
    one = _group("one", [_member(0, 0, [1]), _member(1, 0, [1])], cohesion=1.0)
    kept = resolve_overlaps([one, two], refit=lambda g, m: None)
    assert [g.label for g in kept] == ["two"]


def test_refit_may_reject_a_group():
    a = _group("a", [_member(0, 0, [0]), _member(1, 0, [0])])
    b = _group("b", [_member(0, 0, [0]), _member(2, 0, [0]), _member(3, 0, [0])])
    kept = resolve_overlaps([a, b], refit=lambda g, m: None)
    assert [g.label for g in kept] == ["b"]  # 3 members first; a lost line 0 and was rejected


def test_order_lines_members_cohesion_position():
    g1 = _group("one-line", [_member(0, 0, [0]), _member(0, 2, [2]), _member(0, 4, [4])], 1.0)
    g2 = _group("two-lines", [_member(0, 6, [6]), _member(1, 0, [0])], 0.8)
    g3 = _group("two-lines-better", [_member(1, 3, [3]), _member(2, 0, [0])], 0.9)
    g4 = _group("two-lines-three", [_member(1, 5, [5]), _member(2, 2, [2]), _member(2, 4, [4])], 0.8)
    g5 = _group("tie-later", [_member(2, 6, [6]), _member(3, 0, [0])], 0.8)
    assert [g.label for g in order_groups([g1, g5, g2, g3, g4])] == [
        "two-lines-three", "two-lines-better", "two-lines", "tie-later", "one-line",
    ]


def test_order_caps_groups():
    groups = [_group(str(i), [_member(i, 0, [0]), _member(i + 100, 0, [0])]) for i in range(30)]
    ordered = order_groups(groups)
    assert len(ordered) == MAX_MAP_GROUPS
    assert [g.label for g in ordered[:3]] == ["0", "1", "2"]
