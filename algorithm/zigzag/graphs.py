"""Closed centered windows and induced maps on connected components."""

from collections import Counter
from dataclasses import dataclass

import numpy as np
from scipy.sparse import csr_array
from scipy.sparse.csgraph import connected_components


class Forest:
    def __init__(self, size):
        self.parent = list(range(size))
        self.sizes = [1] * size

    def root(self, node):
        while self.parent[node] != node:
            self.parent[node] = self.parent[self.parent[node]]
            node = self.parent[node]
        return node

    def join(self, left, right):
        left, right = self.root(left), self.root(right)
        if left == right:
            return left
        if self.sizes[left] < self.sizes[right]:
            left, right = right, left
        self.parent[right] = left
        self.sizes[left] += self.sizes[right]
        return left


@dataclass(frozen=True)
class Graph:
    nodes: frozenset
    edges: frozenset


def bounds(center, resolution, first, last):
    if type(resolution) is not int or resolution < 0 or resolution % 2:
        raise ValueError("Resolution must be a nonnegative even number of sampling steps")
    radius = resolution // 2
    return max(first, center - radius), min(last, center + radius)


def windows(frames, resolution):
    """Maintain multiplicities while moving the closed window by one frame."""
    nodes, edges = Counter(), Counter()
    left = right = 0
    for center in range(len(frames)):
        lo, hi = bounds(center, resolution, 0, len(frames) - 1)
        while left < lo:
            frame = frames[left]
            for active, values in ((nodes, frame.nodes), (edges, frame.edges)):
                for key in values:
                    active[key] -= 1
                    if active[key] == 0:
                        del active[key]
            left += 1
        while right <= hi:
            frame = frames[right]
            nodes.update(frame.nodes)
            edges.update(frame.edges)
            right += 1
        yield Graph(frozenset(nodes), frozenset(edges))


def components(graph, population):
    # Union operations run in SciPy, including on dense window contact sets.
    if not graph.nodes:
        return ()
    if not graph.edges:
        return tuple((node,) for node in sorted(graph.nodes))
    pairs = np.array(list(graph.edges), dtype=np.int32)
    matrix = csr_array((np.ones(len(pairs), dtype=np.int8), (pairs[:, 0], pairs[:, 1])),
                       shape=(population, population))
    _, labels = connected_components(matrix, directed=False)
    groups = {}
    for node in sorted(graph.nodes):
        groups.setdefault(labels[node], []).append(node)
    return tuple(tuple(group) for group in groups.values())


def bridge(left, right):
    """Components of the union and both inclusions, with no edge materialization."""
    split = len(left)
    forest = Forest(split + len(right))
    owner = {node: i for i, group in enumerate(left) for node in group}
    for j, group in enumerate(right, split):
        for node in group:
            if node in owner:
                forest.join(owner[node], j)
    labels, members = {}, []
    maps = []
    for i, group in enumerate((*left, *right)):
        root = forest.root(i)
        if root not in labels:
            labels[root] = len(members)
            members.append(set())
        label = labels[root]
        maps.append(label)
        members[label].update(group)
    return tuple(tuple(sorted(group)) for group in members), maps[:split], maps[split:]


def filtration(partitions):
    """Even steps are snapshots, odd steps are unions; arrows hold source-to-target indices."""
    layers = [partitions[0]]
    arrows = []
    for left, right in zip(partitions, partitions[1:]):
        union, forward, backward = bridge(left, right)
        layers.extend((union, right))
        arrows.extend(((True, forward), (False, backward)))
    return layers, arrows


def simplex_operations(left, right):
    """Convert an adjacent pair through its union using face-safe operations."""
    yield from (("add-node", x) for x in sorted(right.nodes - left.nodes))
    yield from (("add-edge", x) for x in sorted(right.edges - left.edges))
    yield from (("remove-edge", x) for x in sorted(left.edges - right.edges))
    yield from (("remove-node", x) for x in sorted(left.nodes - right.nodes))
