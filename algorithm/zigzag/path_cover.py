"""Find a component path cover for fixed exact intervals.

The tree pairing computes intervals with virtual glued edges. A colored path
requires actual intersections, so resolve those cases as a binary assignment
on the real barcode graph. An unsolved instance never receives color data.
"""

from collections import defaultdict
from time import monotonic

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_array


def adjacency(layers, arrows):
    links = []
    for k, (forward, mapping) in enumerate(arrows):
        step = [set() for _ in layers[k]]
        for left, right in (enumerate(mapping) if forward else ((dest, i) for i, dest in enumerate(mapping))):
            step[left].add(right)
        links.append(step)
    return links


def exact_paths(layers, arrows, bars, time_limit=8):
    deadline = monotonic() + 2 * time_limit
    links = adjacency(layers, arrows)
    memberships = [[set(group) for group in step] for step in layers]
    projected = {}
    for step in range(0, len(layers) - 2, 2):
        projected[step] = [
            {end for middle in next_layer for end in links[step + 1][middle]
             if not memberships[step][index].isdisjoint(memberships[step + 2][end])}
            for index, next_layer in enumerate(links[step])
        ]

    assigned = defaultdict(list)
    columns, rows, coefficients, lower, upper = [], [], [], [], []
    domains = []
    n = 0

    def constraint(items, lo, hi):
        row = len(lower)
        for i, value in items:
            columns.append(i)
            rows.append(row)
            coefficients.append(value)
        lower.append(lo)
        upper.append(hi)

    for bar in bars:
        if monotonic() >= deadline or n > 250_000:
            return None
        supported = [set() for _ in range(bar.stop - bar.birth)]
        supported[-1].update(range(len(layers[bar.stop - 1])))
        for step in range(bar.stop - 2, bar.birth - 1, -1):
            j = step - bar.birth
            supported[j].update(i for i, targets in enumerate(links[step]) if targets & supported[j + 1])
        for step in range(bar.birth + 1, bar.stop):
            j = step - bar.birth
            reachable = set().union(*(links[step - 1][i] for i in supported[j - 1]))
            supported[j].intersection_update(reachable)
        if not all(supported):
            return None

        indices = []
        for step, valid in enumerate(supported, bar.birth):
            group = {}
            for i in sorted(valid):
                group[i] = n
                assigned[step, i].append(n)
                n += 1
            indices.append(group)
            constraint(((idx, 1) for idx in group.values()), 1, 1)
        domains.append(indices)

        for j, current in enumerate(indices):
            step = j + bar.birth
            for gap, lookup in ((1, links), (2, projected)):
                if j + gap >= len(indices) or (gap == 2 and step % 2):
                    continue
                target = indices[j + gap]
                for i, var in current.items():
                    allowed = [(target[k], -1) for k in lookup[step][i] if k in target]
                    constraint([(var, 1), *allowed], -np.inf, 0)

    for step, layer in enumerate(layers):
        for i in range(len(layer)):
            constraint(((var, 1) for var in assigned[step, i]), 1, 1)
    if n == 0:
        return []
    matrix = coo_array((coefficients, (np.array(rows, dtype=np.int32), np.array(columns, dtype=np.int32))),
                       shape=(len(lower), n)).tocsc()
    result = milp(np.zeros(n), integrality=np.ones(n), bounds=Bounds(0, 1),
                  constraints=LinearConstraint(matrix, lower, upper), options={"time_limit": time_limit})
    if result.x is None:
        return None
    return [(bar, tuple(layers[bar.birth + j][next(i for i, v in group.items() if result.x[v] > .5)]
                        for j, group in enumerate(indices)))
            for bar, indices in zip(bars, domains, strict=True)]
