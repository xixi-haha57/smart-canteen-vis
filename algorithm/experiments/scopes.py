"""Exact comparators for published scope, period and node-mode experiments."""

from collections import Counter
from math import ceil
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

from algorithm.contract import read_json, require
from algorithm.zigzag.analysis import build_results, scan
from algorithm.zigzag.graphs import components, windows
from algorithm.zigzag.network import Network
from algorithm.zigzag.release import check, emit, metadata
from scripts.publish_data import write_json

SCOPE_KEYS = ("canteenId", "grades", "nodeMode", "startIndex", "endIndex",
              "candidates", "maxRecommendations", "snapshotIndices")


def peak_periods(rows, start, end, percentage=80):
    present = {row["timeIndex"]: row["presentCount"] for row in rows}
    require(sorted(present) == list(range(start, end + 1)), "Peak rule needs a complete canteen series")
    peak = max(present.values())
    peak_index = next(i for i in range(start, end + 1) if present[i] == peak)
    threshold = ceil(peak * percentage / 100)
    first = last = peak_index
    while first > start and present[first - 1] >= threshold:
        first -= 1
    while last < end and present[last + 1] >= threshold:
        last += 1
    require(start < first <= last < end, "Peak rule did not yield three nonempty intervals")
    return {"percentage": percentage, "threshold": threshold, "peakIndex": peak_index, "peakPresent": peak,
            "periods": [
                {"id": "before", "startIndex": start, "endIndex": first - 1},
                {"id": "peak", "startIndex": first, "endIndex": last},
                {"id": "after", "startIndex": last + 1, "endIndex": end},
            ]}


def graph_stats(frames, r, population):
    counts = []
    for graph in windows(frames, r):
        endpoints = {node for edge in graph.edges for node in edge}
        counts.append((len(graph.nodes), len(graph.edges), len(graph.nodes - endpoints), len(components(graph, population))))
    return {field: {"mean": mean(values), "max": max(values), "min": min(values)}
            for field, values in zip(("nodes", "edges", "isolated", "components"), zip(*counts), strict=True)}


def durations(intervals, frame_count, interval_seconds):
    # The mathematical filtration takes half a sample per layer in this
    # descriptive histogram. Open intervals are right-censored at the last layer.
    size = 2 * frame_count - 1
    lengths = sorted(((size if end is None else end) - start) * interval_seconds / 2 for start, end in intervals)
    cuts = (60, 300, 900, 1800)
    distribution = [0] * (len(cuts) + 1)
    for length in lengths:
        distribution[sum(length >= limit for limit in cuts)] += 1
    return {"medianSeconds": median(lengths) if lengths else None, "maxSeconds": max(lengths, default=0),
            "rightCensored": sum(end is None for _, end in intervals),
            "cutSeconds": list(cuts), "bins": distribution}


def frame_network(network, analysis):
    return network.frames(analysis["canteenId"], analysis["grades"], analysis["nodeMode"],
                          analysis["startIndex"], analysis["endIndex"])


def reference_network(network, analysis, results, elapsed, label):
    frames = frame_network(network, analysis)
    scope = {key: analysis[key] for key in ("analysisId", "resultVersion", "canteenId", "startIndex",
                                          "endIndex", "grades", "nodeMode", "datasetId")}
    mathematical = results["barcodes"]["mathematical"]
    r = 32
    intervals = next(row["intervals"] for row in mathematical if row["steps"] == r)
    resolutions = results["resolutions"]
    return {"label": label, **scope, "referenceSteps": r, "seconds": elapsed, "frameCount": len(frames),
            "instantNodes": len(set().union(*(frame.nodes for frame in frames))),
            "contactRecords": sum(len(frame.edges) for frame in frames),
            "windowStats": graph_stats(frames, r, len(network.ids)),
            "bars": len(intervals), "durations": durations(intervals, len(frames), analysis["sampleIntervalSeconds"]),
            "points": resolutions["points"], "recommendations": resolutions["recommendations"],
            "scales": resolutions["scales"], "observations": resolutions["observations"]}


def read_results(directory):
    return {name: read_json(directory / f"{name}.json") for name in ("barcodes", "resolutions", "snapshots")}


def network_experiments(public, output, version):
    base = public / "zigzag"
    catalog = read_json(base / "index.json")["analyses"]
    def baseline(mode):
        return next(a for a in catalog if a["datasetId"] == "class_release" and a["canteenId"] == "sim-c1"
                    and a["nodeMode"] == mode and not a["grades"] and a["startIndex"] == 0 and a["endIndex"] == 540)
    paper, presence = (baseline(mode) for mode in ("paper", "presence"))
    require(all(paper[k] == presence[k] for k in ("inputHash", "datasetVersion", "startIndex", "endIndex",
                                                "candidates", "maxRecommendations")), "Node-mode comparator is not matched")
    root = public / paper["datasetId"] / paper["datasetVersion"]
    network = Network(root)
    require(network.fingerprint == paper["inputHash"], "Active source hash does not match baseline")
    traffic = [r for r in read_json(root / "preview.json")["rows"] if r["canteenId"] == paper["canteenId"]]
    split = peak_periods(traffic, paper["startIndex"], paper["endIndex"])
    settings = {key: paper[key] for key in SCOPE_KEYS}
    def timed_reference(analysis, label):
        results = read_results(base / analysis["analysisId"] / analysis["resultVersion"])
        frames = frame_network(network, analysis)
        clock = perf_counter()
        mathematical, points, peaks = scan(frames, len(network.ids), analysis["candidates"],
                                           analysis["sampleIntervalSeconds"], analysis["maxRecommendations"])
        elapsed = perf_counter() - clock
        require((mathematical, points, peaks) == (results["barcodes"]["mathematical"],
            results["resolutions"]["points"], results["resolutions"]["recommendations"]), "Reference scan changed")
        return reference_network(network, analysis, results, elapsed, label)
    global_result = timed_reference(paper, "global")
    comparison = [global_result, timed_reference(presence, "presence")]

    def precompute(label, grades, start, end):
        context = {**settings, "grades": grades, "startIndex": start, "endIndex": end,
                   "snapshotIndices": sorted({start, (start + end) // 2, end})}
        analysis = metadata(network, context, version)
        result_path = output / "bundles" / analysis["analysisId"] / version
        timing_path = result_path.parent / f"{version}-timing.json"
        if not result_path.exists():
            frames = frame_network(network, analysis)
            clock = perf_counter()
            scanned = scan(frames, len(network.ids), analysis["candidates"],
                           analysis["sampleIntervalSeconds"], analysis["maxRecommendations"])
            elapsed = perf_counter() - clock
            results = build_results(network, frames, context, scanned)
            result_path.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=result_path.parent) as temp:
                stage = Path(temp) / "bundle"
                stage.mkdir()
                emit(stage, analysis, results)
                write_json(timing_path, {"seconds": elapsed, "releaseSeconds": perf_counter() - clock})
                stage.rename(result_path)
        results = read_results(result_path)
        check(result_path, network)
        timing = read_json(timing_path)
        summary = {**reference_network(network, analysis, results, timing["seconds"], label), **timing}
        print(f"{label}: {summary['seconds']:.2f}s, verified {[r['steps'] for r in summary['observations'] if r['membershipStatus'] == 'verified']}", flush=True)
        return summary

    grades = [global_result]
    for group in (["year1"], ["year2"], ["year3"], ["year4"], ["year1", "year2"], ["year3", "year4"]):
        grades.append(precompute("+".join(group), group, paper["startIndex"], paper["endIndex"]))
    periods = [global_result, *(precompute(row["id"], [], row["startIndex"], row["endIndex"]) for row in split["periods"])]
    zero = zero_score_audit(public, catalog)
    return {"kind": "networks", "version": version, "source": "synthetic", "datasetId": paper["datasetId"],
            "datasetVersion": paper["datasetVersion"], "inputHash": paper["inputHash"],
            "algorithmVersion": paper["algorithmVersion"], "seed": network.manifest["seed"],
            "configHash": network.manifest["simulation"]["configHash"], "startTime": paper["startTime"],
            "sampleIntervalSeconds": paper["sampleIntervalSeconds"], "candidates": paper["candidates"],
            "peakRule": split, "grades": grades, "periods": periods, "nodeModes": comparison, "zeroScoreAudit": zero}


def zero_score_audit(public, catalog):
    results = []
    networks = {}
    for analysis in catalog:
        if analysis["nodeMode"] != "presence" or analysis["grades"]:
            continue
        scene, version = analysis["datasetId"], analysis["datasetVersion"]
        key = (scene, version)
        if key not in networks:
            networks[key] = Network(public / scene / version)
        network = networks[key]
        require(network.fingerprint == analysis["inputHash"], "Presence audit source hash differs")
        root = public / "zigzag" / analysis["analysisId"] / analysis["resultVersion"]
        source = read_results(root)
        frames = frame_network(network, analysis)
        counts = Counter(node for frame in frames for node in frame.nodes)
        representatives = []
        for r in (2, 90):
            intervals = next(row["intervals"] for row in source["barcodes"]["mathematical"] if row["steps"] == r)
            representatives.append({"steps": r, "bars": len(intervals),
                "durations": durations(intervals, len(frames), analysis["sampleIntervalSeconds"]),
                "stats": graph_stats(frames, r, len(network.ids))})
        points = source["resolutions"]["points"]
        results.append({"datasetId": scene, "canteenId": analysis["canteenId"], "analysisId": analysis["analysisId"],
            "resultVersion": analysis["resultVersion"], "sampledLifetimeSeconds": median(n * analysis["sampleIntervalSeconds"] for n in counts.values()),
            "peakScoreSeconds": max(p["scoreSeconds"] for p in points),
            "rawSeconds": sorted(set(p["distanceSeconds"] for p in points)),
            "shiftSeconds": sorted(set(p["shiftSeconds"] for p in points)), "windows": representatives})
    return results
