"""Exact bottleneck distance using integer capacitated matching."""

from collections import Counter
from math import inf

import numpy as np
from scipy.sparse import coo_array
from scipy.sparse.csgraph import maximum_flow
from scipy.spatial import cKDTree


def bottleneck(left, right):
    """Return exact distance for integer endpoints, with infinity supported.

    The feasibility grid is in half-coordinate units. Multiplicities are
    capacities and the two diagonal vertices represent reusable copies.
    """
    left, right = Counter(left), Counter(right)
    if any(int(birth) != birth or (death != inf and (int(death) != death or death < birth))
           for birth, death in (*left, *right)):
        raise ValueError("Bottleneck expects integer endpoints and nonnegative interval lengths")
    if left == right:
        return 0.0
    infinite_left = sorted(b for (b, d), n in left.items() if d == inf for _ in range(n))
    infinite_right = sorted(b for (b, d), n in right.items() if d == inf for _ in range(n))
    if len(infinite_left) != len(infinite_right):
        return inf
    base = max((abs(a - b) for a, b in zip(infinite_left, infinite_right)), default=0)
    left = {p: n for p, n in left.items() if p[1] != inf and p[0] != p[1]}
    right = {p: n for p, n in right.items() if p[1] != inf and p[0] != p[1]}
    upper = max((d - b for b, d in (*left, *right)), default=0)
    if not left or not right:
        return max(base, upper / 2)

    a, b = np.array(list(left), dtype=np.int64), np.array(list(right), dtype=np.int64)
    m, n = len(a), len(b)
    lsize, rsize = sum(left.values()), sum(right.values())
    source, la, rb, sink = m + n, m + n + 1, m + n + 2, m + n + 3
    total = lsize + rsize
    tree = cKDTree(b)
    fixed_x = [source] * m + list(range(m, m + n)) + [source, rb, la]
    fixed_y = list(range(m)) + [sink] * n + [la, sink, rb]
    fixed_c = list(left.values()) + list(right.values()) + [rsize, lsize, total]

    def feasible(limit):
        # When both points are diagonal-matchable such edges are redundant.
        la_mask = a[:, 1] - a[:, 0] <= limit
        rb_mask = b[:, 1] - b[:, 0] <= limit
        pairs = tree.query_ball_point(a, limit // 2, p=inf)
        x, y, cap = fixed_x.copy(), fixed_y.copy(), fixed_c.copy()
        for i, neighbors in enumerate(pairs):
            if la_mask[i]:
                x.append(i)
                y.append(rb)
                cap.append(left[tuple(a[i])])
            for j in neighbors:
                if not (la_mask[i] and rb_mask[j]):
                    x.append(i)
                    y.append(m + j)
                    cap.append(total)
        for j in np.flatnonzero(rb_mask):
            x.append(la)
            y.append(m + j)
            cap.append(right[tuple(b[j])])
        matrix = coo_array((np.array(cap, dtype=np.int32),
                           (np.array(x, dtype=np.int32), np.array(y, dtype=np.int32))),
                           shape=(sink + 1, sink + 1)).tocsr()
        return maximum_flow(matrix, source, sink).flow_value == total

    lower = -1
    while upper - lower > 1:
        middle = (lower + upper) // 2
        if feasible(middle):
            upper = middle
        else:
            lower = middle
    return max(base, upper / 2)
