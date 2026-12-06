"""Compare a representative curve with the saved, pinned author Notebook output."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
from math import isclose
from pathlib import Path

from algorithm.contract import read_json, require
from algorithm.resolution.curve import diagram, suggestion
from algorithm.zigzag.graphs import Graph, components, filtration
from algorithm.zigzag.persistence import persistence
from scripts.publish_data import write_json

DATA_HASH = "b4bf2cf62a067431b441247783a9f80011521be35729b475d354d96115a33c82"
NOTEBOOK_COMMIT = "c9bd8785870b47cc0488f62658495198d98aa696"


def author_windows(edges_by_time, resolution):
    # A contact at s is active at k when s - r/2 <= k < s + r/2.
    # Consequently a snapshot reads raw contact times in (k-r/2, k+r/2].
    population = 1 + max(node for frame in edges_by_time for edge in frame for node in edge)
    active = Counter()
    first = past = 0
    for center in range(len(edges_by_time)):
        left = max(0, center - resolution // 2 + 1)
        right = min(len(edges_by_time), center + resolution // 2 + 1)
        while first < left:
            active.subtract(edges_by_time[first])
            active = +active
            first += 1
        while past < right:
            active.update(edges_by_time[past])
            past += 1
        yield components(Graph(frozenset(n for edge in active for n in edge), frozenset(active)), population)


def compare(data, reference):
    require(sha256(data.read_bytes()).hexdigest() == DATA_HASH, "PrimarySchool input does not match pinned notebook")
    summary = read_json(reference / "summary.json")
    require(summary["official_commit"] == NOTEBOOK_COMMIT and summary["Tmax"] == 2000 and
            (summary["TypeResolution"], summary["TypeNodes"]) == ("sliding", "active"), "Incompatible reference")
    source = [tuple(map(int, line.split())) for line in data.read_text().splitlines() if line.strip()]
    ids = {raw: i for i, raw in enumerate(sorted({n for a, b, _ in source for n in (a, b)}))}
    frames = [set() for _ in range(summary["Tmax"])]
    for a, b, t in source:
        if a != b and 0 <= t < len(frames):
            frames[t].add(tuple(sorted((ids[a], ids[b]))))
    with (reference / "suggestion-curve.csv").open(newline="", encoding="utf-8") as stream:
        expected = {(int(row["r_left"]), int(row["r_right"])): row for row in csv.DictReader(stream)}
    candidates = list(range(2, 22, 2))
    diagrams = []
    for r in candidates:
        layers, maps = filtration(list(author_windows(frames, r)))
        diagrams.append(diagram(persistence(map(len, layers), maps), len(layers)))
    points = []
    for row in suggestion(candidates, diagrams, 1):
        author = expected[row["leftSteps"], row["rightSteps"]]
        raw, score = float(author["distance"]), float(author["normalized"])
        points.append({**row, "authorDistance": raw, "authorScore": score,
            "distanceMatches": isclose(row["distanceSeconds"], raw, abs_tol=1e-9),
            "scoreMatches": isclose(row["scoreSeconds"], score, abs_tol=1e-9)})
    return {"commit": NOTEBOOK_COMMIT, "inputHash": DATA_HASH, "Tmax": len(frames), "candidates": candidates,
            "points": points, "matches": sum(row["distanceMatches"] and row["scoreMatches"] for row in points)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = compare(args.data, args.reference)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(args.output, result)
    print(f'{result["matches"]}/{len(result["points"])} matching curve points')


if __name__ == "__main__":
    main()
