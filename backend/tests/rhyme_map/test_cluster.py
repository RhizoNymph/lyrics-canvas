"""Average-linkage clustering with cannot-links."""

import numpy as np

from app.services.phonetics.map.cluster import average_linkage


def _matrix(n, pairs):
    m = np.zeros((n, n))
    for (i, j), v in pairs.items():
        m[i, j] = m[j, i] = v
    return m


def test_merges_mutual_neighbours_and_drops_singletons():
    sim = _matrix(4, {(0, 1): 1.0, (1, 2): 0.9, (0, 2): 0.9})
    assert average_linkage(sim, np.zeros((4, 4), dtype=bool), 0.75) == [(0, 1, 2)]


def test_average_linkage_stops_below_threshold():
    sim = _matrix(3, {(0, 1): 1.0, (1, 2): 1.0})  # 0 and 2 do not pair: the average is 0.5
    assert average_linkage(sim, np.zeros((3, 3), dtype=bool), 0.75) == [(0, 1)]


def test_cannot_link_blocks_a_merge_and_propagates():
    sim = _matrix(3, {(0, 1): 1.0, (0, 2): 1.0, (1, 2): 1.0})
    cannot = np.zeros((3, 3), dtype=bool)
    cannot[1, 2] = cannot[2, 1] = True
    assert average_linkage(sim, cannot, 0.75) == [(0, 1)]


def test_ties_take_the_lowest_pair_first():
    sim = _matrix(4, {(0, 1): 1.0, (2, 3): 1.0, (1, 2): 1.0})
    cannot = np.zeros((4, 4), dtype=bool)
    cannot[0, 2] = cannot[2, 0] = True
    cannot[1, 3] = cannot[3, 1] = True
    # (0, 1) merges first; {0, 1} cannot take 2; then (2, 3)
    assert average_linkage(sim, cannot, 0.75) == [(0, 1), (2, 3)]


def test_empty_and_single():
    assert average_linkage(np.zeros((0, 0)), np.zeros((0, 0), dtype=bool), 0.75) == []
    assert average_linkage(np.zeros((1, 1)), np.zeros((1, 1), dtype=bool), 0.75) == []
