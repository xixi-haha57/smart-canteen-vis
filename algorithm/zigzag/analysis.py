"""Scan scales, then materialize memberships and observations only where needed."""

from collections import Counter, defaultdict
from time import perf_counter

from algorithm.resolution.curve import diagram, peaks, suggestion

from .color import color_paths, verify_colors
from .graphs import bounds, components, filtration, windows
from .persistence import persistence
from .path_cover import exact_paths

ALGORITHM_VERSION = "1.0.0"


def compute(frames, resolution, population):
    partitions = [components(graph, population) for graph in windows(frames, resolution)]
    layers, arrows = filtration(partitions)
    return layers, arrows, persistence(map(len, layers), arrows)


def component_id(step, number):
    return f"c-{step}-{number}"


def event_rows(layers, arrows, start):
    result = []
    for step, (forward, mapping) in enumerate(arrows, 1):
        groups = defaultdict(list)
        for i, target in enumerate(mapping):
            groups[target].append(i)
        for target, sources in groups.items():
            if len(sources) < 2:
                continue
            if forward:
                before = [component_id(step - 1, i) for i in sources]
                after = [component_id(step, target)]
            else:
                before = [component_id(step - 1, target)]
                after = [component_id(step, i) for i in sources]
            result.append({"step": step, "leftIndex": start + (step - 1) // 2,
                           "rightIndex": start + (step + 1) // 2, "kind": "merge" if forward else "split",
                           "fromComponentIds": before, "toComponentIds": after})
    return result


def materialize(network, frames, resolution, computed, settings, *, membership_time_limit=8):
    layers, arrows, bars = computed
    paths = color_paths(layers, arrows)
    def check_paths(paths):
        verify_colors(layers, bars, paths)
        for bar, members in paths:
            real = members[(-bar.birth) % 2::2]
            if any(set(a).isdisjoint(b) for a, b in zip(real, real[1:])):
                raise ArithmeticError("A color path breaks across original snapshots")

    try:
        check_paths(paths)
    except ArithmeticError:
        paths = exact_paths(layers, arrows, bars, time_limit=membership_time_limit)
        if paths is not None:
            check_paths(paths)
    verified = paths is not None
    paths = paths or []
    start, end = settings["startIndex"], settings["endIndex"]
    selected = set(settings["snapshotIndices"])
    members_by_step = [dict() for _ in layers]
    colored = []
    for i, (bar, path) in enumerate(paths):
        identity = f"b-{resolution}-{i}"
        samples = []
        for offset, members in enumerate(path):
            step = bar.birth + offset
            members_by_step[step][members] = identity
            if step % 2 == 0:
                counts = Counter(network.grades[n] for n in members)
                samples.append({"timeIndex": start + step // 2, "memberIds": [network.ids[n] for n in members],
                                "gradeCounts": [counts[f"year{g}"] for g in range(1, 5)], "size": len(members)})
        colored.append({"barId": identity, "birthStep": bar.birth,
                        "deathStepExclusive": bar.stop if bar.stop < len(layers) else None,
                        "samples": samples})
    stats, detail = [], []
    for i, graph in enumerate(windows(frames, resolution)):
        index = start + i
        groups = layers[2 * i]
        lo, hi = bounds(index, resolution, start, end)
        stats.append({"timeIndex": index, "nodeCount": len(graph.nodes), "edgeCount": len(graph.edges),
                      "componentCount": len(groups), "windowStartIndex": lo, "windowEndIndex": hi})
        if index in selected:
            detail.append({"timeIndex": index, "windowStartIndex": lo, "windowEndIndex": hi,
                           "nodes": [{"id": network.ids[n], "grade": network.grades[n],
                                      "componentId": component_id(2 * i, j),
                                      "barId": members_by_step[2 * i].get(group)}
                                     for j, group in enumerate(groups) for n in group],
                           "edges": [[network.ids[a], network.ids[b]] for a, b in sorted(graph.edges)]})
    return ({"steps": resolution, "status": "verified" if verified else "unavailable",
             "barCount": len(bars), "paths": colored},
            {"steps": resolution, "frames": stats, "details": detail}, event_rows(layers, arrows, start))


def scan(frames, population, candidates, step_seconds, maximum, progress=None):
    if len(candidates) < 2 or sorted(set(candidates)) != candidates or any(r <= 0 or r % 2 for r in candidates):
        raise ValueError("Provide at least two increasing, positive even candidates")
    size = 2 * len(frames) - 1
    mathematical = []
    diagrams = []
    for r in candidates:
        clock = perf_counter()
        _, _, bars = compute(frames, r, population)
        if progress:
            progress(r, len(bars), perf_counter() - clock)
        diagrams.append(diagram(bars, size))
        mathematical.append({"steps": r, "intervals": [[b.birth, b.stop if b.stop < size else None] for b in bars]})
    curve = suggestion(candidates, diagrams, step_seconds)
    return mathematical, curve, peaks(curve, maximum)


def analyze(network, settings, progress=None, *, membership_time_limit=8):
    start, end = settings["startIndex"], settings["endIndex"]
    frames = network.frames(settings["canteenId"], settings["grades"], settings["nodeMode"], start, end)
    scanned = scan(frames, len(network.ids), settings["candidates"],
        network.manifest["sampleIntervalSeconds"], settings["maxRecommendations"], progress)
    return build_results(network, frames, settings, scanned, membership_time_limit=membership_time_limit)


def build_results(network, frames, settings, scanned, *, membership_time_limit=8):
    mathematical, curve, recommendations = scanned
    candidates = settings["candidates"]
    population = len(network.ids)

    # Keep two scanned reference scales available even for a flat curve.
    display = sorted({0, candidates[0], candidates[-1], *(row["rightSteps"] for row in recommendations)})
    colored, snapshots, events = [], [], []
    for r in display:
        paths, snap, changes = materialize(network, frames, r, compute(frames, r, population), settings,
                                           membership_time_limit=membership_time_limit)
        colored.append(paths)
        snapshots.append(snap)
        events.append({"steps": r, "events": changes})
    return {"resolutions": {"points": curve, "recommendations": recommendations,
                             "observations": [{"steps": x["steps"], "barCount": x["barCount"],
                                               "membershipStatus": x["status"]} for x in colored],
                             "scales": [{"steps": x["steps"], "barCount": len(x["intervals"])}
                                        for x in mathematical]},
            "barcodes": {"mathematical": mathematical, "colored": colored},
            "snapshots": {"scales": snapshots}, "events": {"scales": events}}
