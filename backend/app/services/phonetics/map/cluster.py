"""Average-linkage agglomerative clustering with cannot-links (the word_bank/families.py
approach): repeatedly merge the two clusters with the highest average pairwise similarity while it
is at least ``min_score``; two clusters holding a conflicting pair never merge. Ties go to the
lowest ``(row, column)`` pair, so the result is deterministic for a given input order.
"""

from __future__ import annotations

import numpy as np


def average_linkage(similarity: np.ndarray, cannot: np.ndarray, min_score: float) -> list[tuple[int, ...]]:
    """Clusters of two or more indices (each sorted), ordered by their smallest index."""
    n = similarity.shape[0]
    if n < 2:
        return []
    members: dict[int, list[int]] = {i: [i] for i in range(n)}
    linkage = similarity.astype(np.float64, copy=True)
    blocked = cannot.astype(bool, copy=True)
    np.fill_diagonal(blocked, True)
    while len(members) > 1:
        masked = np.where(blocked, -np.inf, linkage)
        flat = int(np.argmax(masked))  # first maximum in row-major order: the lowest (row, column)
        i, j = divmod(flat, n)
        if not masked[i, j] >= min_score:
            break
        if j < i:
            i, j = j, i
        size_i, size_j = len(members[i]), len(members[j])
        merged = (size_i * linkage[i] + size_j * linkage[j]) / (size_i + size_j)
        linkage[i, :] = merged
        linkage[:, i] = merged
        joined = blocked[i] | blocked[j]
        blocked[i, :] = joined
        blocked[:, i] = joined
        blocked[j, :] = True
        blocked[:, j] = True
        blocked[i, i] = True
        members[i].extend(members.pop(j))
    clusters = [tuple(sorted(m)) for m in members.values() if len(m) > 1]
    return sorted(clusters)
