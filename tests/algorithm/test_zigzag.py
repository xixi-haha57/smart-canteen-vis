from itertools import combinations
from math import inf
from random import Random

import pytest

from algorithm.resolution.bottleneck import bottleneck
from algorithm.resolution.curve import diagram, peaks, suggestion
from algorithm.zigzag.color import color_paths, verify_colors
from algorithm.zigzag.graphs import Graph, components, filtration, simplex_operations, windows
from algorithm.zigzag.persistence import Interval, persistence
from algorithm.zigzag.path_cover import exact_paths
from algorithm.zigzag.release import check, emit, metadata, publish
from algorithm.zigzag.analysis import analyze
from algorithm.contract import read_json
from scripts.publish_data import write_json


def graph(nodes=(), edges=()):
    return Graph(frozenset(nodes), frozenset(edges))


def reduce(vector, basis):
    while vector and vector.bit_length() in basis:
        vector ^= basis[vector.bit_length()]
    return vector


def add(vector, basis):
    vector = reduce(vector, basis)
    if vector:
        basis[vector.bit_length()] = vector


def generalized_rank(dimensions, arrows, start, end):
    """Brute force the inverse limit, then map it into the direct limit over F2."""
    dims = dimensions[start:end + 1]
    offsets = [sum(dims[:i]) for i in range(len(dims))]
    equations = []
    quotient = {}
    for i, (forward, mapping) in enumerate(arrows[start:end]):
        source, target = (i, i + 1) if forward else (i + 1, i)
        masks = [1 << (offsets[target] + j) for j in range(dims[target])]
        for j, dest in enumerate(mapping):
            bit = 1 << (offsets[source] + j)
            add(bit | (1 << (offsets[target] + dest)), quotient)
            masks[dest] |= bit
        equations.extend(masks)
    image = quotient.copy()
    for value in range(1 << sum(dims)):
        if all((value & equation).bit_count() % 2 == 0 for equation in equations):
            add(value & ((1 << dims[0]) - 1), image)
    return len(image) - len(quotient)


def intervals(graphs):
    layers, arrows = filtration([components(g, 4) for g in graphs])
    dims = list(map(len, layers))
    bars = persistence(dims, arrows)
    verify_colors(layers, bars, color_paths(layers, arrows))
    for start in range(len(layers)):
        for end in range(start, len(layers)):
            assert sum(b.birth <= start <= end < b.stop for b in bars) == generalized_rank(dims, arrows, start, end)
    return bars


@pytest.mark.parametrize(("graphs", "expected"), [
    ([graph([0])] * 2, [(0, 3)]),
    ([graph([0, 1])] * 2, [(0, 3), (0, 3)]),
    ([graph([0, 1]), graph([0, 1], [(0, 1)])], [(0, 1), (0, 3)]),
    ([graph([0, 1], [(0, 1)]), graph([0, 1])], [(0, 3), (2, 3)]),
    ([graph([0, 1], [(0, 1)]), graph([0, 1]), graph([0, 1], [(0, 1)])], [(0, 5), (2, 3)]),
    ([graph(), graph([0]), graph()], [(1, 4)]),
    ([graph()] * 3, []),
    ([graph([0, 1], [(0, 1)]), graph([1, 2], [(1, 2)])], [(0, 3)]),
    ([graph([0]), graph([1])], [(0, 2), (1, 3)]),
])
def test_exact_small_quivers(graphs, expected):
    assert intervals(graphs) == [Interval(*bar) for bar in expected]


def test_random_small_quivers_against_limit_colimit_rank():
    rng = Random(16)
    for _ in range(40):
        graphs = []
        for _ in range(3):
            nodes = [i for i in range(3) if rng.random() < .75]
            graphs.append(graph(nodes, [pair for pair in combinations(nodes, 2) if rng.random() < .5]))
        intervals(graphs)


def test_closed_sliding_windows_and_face_safe_changes():
    frames = [graph([0, 1], [(0, 1)]), graph([1]), graph([1, 2], [(1, 2)]), graph([3])]
    for resolution in (0, 2, 4, 90):
        actual = list(windows(frames, resolution))
        for i, frame in enumerate(actual):
            subset = frames[max(0, i - resolution // 2): i + resolution // 2 + 1]
            assert frame == graph(set().union(*(g.nodes for g in subset)), set().union(*(g.edges for g in subset)))
    assert list(simplex_operations(frames[0], frames[2])) == [
        ("add-node", 2), ("add-edge", (1, 2)), ("remove-edge", (0, 1)), ("remove-node", 0),
    ]
    with pytest.raises(ValueError, match="even"):
        list(windows(frames, 1))


@pytest.mark.parametrize(("a", "b", "distance"), [
    ([], [], 0), ([(0, 3)], [], 1.5), ([(0, 4)], [(1, 5)], 1),
    ([(0, 6)] * 2, [(0, 6)], 3), ([(1, inf)], [(3, inf)], 2),
    ([(1, inf)], [], inf), ([(0, 1), (2, 8)], [(3, 9)], 1),
    ([(0, 10), (1, 11)], [(1, 11), (2, 12)], 1),
])
def test_bottleneck(a, b, distance):
    assert bottleneck(a, b) == bottleneck(b, a) == distance
    assert bottleneck(a, a) == 0


def test_projection_shift_and_peaks():
    assert diagram([Interval(0, 5), Interval(1, 2)], 5) == [(0, 3), (1, 1)]
    curve = suggestion([2, 4, 6, 8], [[(0, 40)], [(0, 40)], [(4, 40)], [(4, 40)]], 20)
    assert [x["scoreSeconds"] for x in curve] == [0, 60, 0]
    assert [p["rightSteps"] for p in peaks(curve)] == [6]
    assert peaks(curve[:1]) == []


def test_path_cover_respects_original_snapshot_intersection():
    parts = [((0, 1, 2), (3, 4)), ((0, 3), (4, 5, 6))]
    layers, arrows = filtration(parts)
    bars = persistence(map(len, layers), arrows)
    paths = exact_paths(layers, arrows, bars)
    verify_colors(layers, bars, paths)
    assert all(set(path[0]) & set(path[-1]) for bar, path in paths if bar == Interval(0, 3))


def test_companion_release_checks_snapshot_evidence(tmp_path):
    class SmallNetwork:
        manifest = {"datasetId": "normal_lunch", "datasetVersion": "1.0.1",
                    "sampleIntervalSeconds": 20, "startTime": "2026-06-15T11:00:00+08:00"}
        fingerprint = "a" * 64
        end = 2
        ids = ["student-a", "student-b"]
        grades = ["year1", "year2"]

        def frames(self, *_):
            return [graph([0, 1]), graph([0, 1], [(0, 1)]), graph([0, 1])]

    network = SmallNetwork()
    settings = {"canteenId": None, "grades": [], "nodeMode": "presence", "startIndex": 0, "endIndex": 2,
                "candidates": [2, 4], "maxRecommendations": 5, "snapshotIndices": [0, 1, 2]}
    analysis = metadata(network, settings, "1.0.0")
    source = tmp_path / "source"
    source.mkdir()
    emit(source, analysis, analyze(network, settings))
    assert check(source, network) == analysis
    destination = tmp_path / "public"
    release = publish(source, destination, network)
    assert release.is_dir()
    assert read_json(destination / "index.json") == {"analyses": [analysis]}
    snapshots = read_json(source / "snapshots.json")
    snapshots["scales"][0]["details"][0]["edges"].append(["student-a", "student-b"])
    write_json(source / "snapshots.json", snapshots)
    with pytest.raises(ValueError, match="no source evidence"):
        publish(source, destination, network)
