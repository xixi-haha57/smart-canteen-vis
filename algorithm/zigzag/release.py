"""Immutable, source-pinned companion releases alongside simulation data."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from jsonschema import Draft7Validator

from algorithm.contract import ROOT, read_json, require
from algorithm.resolution.curve import diagram, peaks, suggestion
from scripts.publish_data import write_json

from .analysis import ALGORITHM_VERSION, event_rows
from .graphs import bounds, components, filtration, windows
from .persistence import Interval, persistence


SCHEMA = read_json(ROOT / "data" / "zigzag.schema.json")
TABLES = ("resolutions", "barcodes", "snapshots", "events")


def validate(kind, payload):
    validator = Draft7Validator({**SCHEMA, "$ref": f"#/definitions/{kind}"})
    error = next(validator.iter_errors(payload), None)
    if error:
        raise ValueError(f"{kind} {error.json_path}: {error.message}")


def metadata(network, settings, result_version):
    source = network.manifest
    context = {
        "datasetId": source["datasetId"], "datasetVersion": source["datasetVersion"],
        "inputHash": network.fingerprint, "algorithmVersion": ALGORITHM_VERSION,
        "sampleIntervalSeconds": source["sampleIntervalSeconds"], "startTime": source["startTime"],
        **settings,
    }
    encoded = json.dumps(context, sort_keys=True, separators=(",", ":")).encode()
    result = {"analysisId": sha256(encoded).hexdigest()[:24], "resultVersion": result_version, **context}
    validate("analysis", result)
    require(0 <= result["startIndex"] <= result["endIndex"] <= network.end
            and all(result["startIndex"] <= index <= result["endIndex"] for index in result["snapshotIndices"]),
            "Analysis scope or detail index is outside the source")
    return result


def emit(path, analysis, results):
    write_json(path / "analysis.json", analysis)
    for kind in TABLES:
        payload = {"kind": kind, "analysisId": analysis["analysisId"],
                   "resultVersion": analysis["resultVersion"], **results[kind]}
        validate(kind, payload)
        # Compact large paths and snapshots without repeating whitespace.
        with (path / f"{kind}.json").open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            stream.write("\n")


def check(path, network):
    analysis = read_json(path / "analysis.json")
    fields = ("canteenId", "grades", "nodeMode", "startIndex", "endIndex", "candidates",
              "maxRecommendations", "snapshotIndices")
    expected = metadata(network, {k: analysis[k] for k in fields}, analysis["resultVersion"])
    require(analysis == expected, "Analysis provenance does not match input")
    tables = {}
    for name in TABLES:
        content = read_json(path / f"{name}.json")
        validate(name, content)
        require(content["analysisId"] == analysis["analysisId"] and content["resultVersion"] == analysis["resultVersion"],
                "Mixed algorithm result versions")
        tables[name] = content
    curve = tables["resolutions"]
    candidates = analysis["candidates"]
    hz = analysis["sampleIntervalSeconds"]
    require([point["leftSteps"] for point in curve["points"]] == candidates[:-1]
            and [point["rightSteps"] for point in curve["points"]] == candidates[1:], "Invalid curve support")
    for point in curve["points"]:
        shift = (point["rightSteps"] - point["leftSteps"]) * hz / 2
        require(point["shiftSeconds"] == shift and point["scoreSeconds"] == max(0, point["distanceSeconds"] - shift),
                "Invalid sliding-window normalization")
    require(curve["recommendations"] == peaks(curve["points"], analysis["maxRecommendations"]),
            "Invalid recommendation peak selection")
    math_bars = tables["barcodes"]["mathematical"]
    require([x["steps"] for x in math_bars] == candidates and curve["scales"] ==
            [{"steps": x["steps"], "barCount": len(x["intervals"])} for x in math_bars], "Invalid barcode scan support")
    start, end = analysis["startIndex"], analysis["endIndex"]
    limit = 2 * (end - start) + 1
    for scale in math_bars:
        require(all(0 <= start_step < (stop if stop is not None else limit)
                    and (stop is None or stop < limit) for start_step, stop in scale["intervals"]),
                "Invalid mathematical interval")
    diagrams = [diagram([Interval(birth, limit if stop is None else stop)
                         for birth, stop in scale["intervals"]], limit) for scale in math_bars]
    require(curve["points"] == suggestion(candidates, diagrams, hz), "Invalid bottleneck distances")
    frames = network.frames(analysis["canteenId"], analysis["grades"], analysis["nodeMode"], start, end)
    colors = {s["steps"]: s for s in tables["barcodes"]["colored"]}
    require(curve["observations"] == [{"steps": x["steps"], "barCount": x["barCount"],
                                      "membershipStatus": x["status"]} for x in colors.values()],
            "Observation summaries disagree with barcode results")
    display = sorted({0, candidates[0], candidates[-1], *(p["rightSteps"] for p in curve["recommendations"])})
    require(list(colors) == display and [s["steps"] for s in tables["snapshots"]["scales"]] == display
            and [s["steps"] for s in tables["events"]["scales"]] == display, "Invalid observation scales")
    known = dict(zip(network.ids, network.grades, strict=True))
    for snap, event_scale in zip(tables["snapshots"]["scales"], tables["events"]["scales"], strict=True):
        r = snap["steps"]
        verified = colors[r]["status"] == "verified"
        require(len(colors[r]["paths"]) == (colors[r]["barCount"] if verified else 0),
                "Color status disagrees with its paths")
        memberships = defaultdict(dict)
        for bar in colors[r]["paths"]:
            birth, death = bar["birthStep"], bar["deathStepExclusive"]
            stop = limit if death is None else death
            require(0 <= birth < stop <= limit and (death is None or death < limit), "Invalid colored interval")
            require([p["timeIndex"] for p in bar["samples"]] ==
                    [start + k // 2 for k in range(birth, stop) if k % 2 == 0], "Incomplete colored snapshots")
            for sample in bar["samples"]:
                ids = sample["memberIds"]
                grade = Counter(known[n] for n in ids)
                require(len(ids) == sample["size"] and sample["gradeCounts"] ==
                        [grade[f"year{g}"] for g in range(1, 5)], "Invalid colored grade composition")
                group = frozenset(ids)
                require(group not in memberships[sample["timeIndex"]], "Duplicate colored membership")
                memberships[sample["timeIndex"]][group] = bar["barId"]
            require(all(set(a["memberIds"]) & set(b["memberIds"]) for a, b in zip(bar["samples"], bar["samples"][1:])),
                    "Colored membership breaks across observation times")
        if r in candidates and verified:
            scan = math_bars[candidates.index(r)]
            require(Counter(tuple(interval) for interval in scan["intervals"]) ==
                    Counter((p["birthStep"], p["deathStepExclusive"]) for p in colors[r]["paths"]),
                    "Colored and mathematical intervals differ")
        require([d["timeIndex"] for d in snap["details"]] == analysis["snapshotIndices"], "Wrong detail indices")
        detailed = {d["timeIndex"]: d for d in snap["details"]}
        require(len(snap["frames"]) == len(frames), "Missing snapshot frames")
        partitions = []
        for i, (graph, stats) in enumerate(zip(windows(frames, r), snap["frames"], strict=True)):
            t = start + i
            lo, hi = bounds(t, r, start, end)
            expected_groups = components(graph, len(network.ids))
            partitions.append(expected_groups)
            groups = {frozenset(network.ids[n] for n in group) for group in expected_groups}
            require(not verified or groups == memberships[t].keys(), "Colored members are not real window components")
            require(stats == {"timeIndex": t, "windowStartIndex": lo, "windowEndIndex": hi,
                              "nodeCount": len(graph.nodes), "edgeCount": len(graph.edges),
                              "componentCount": len(expected_groups)}, "Snapshot count or bounds mismatch")
            if t in detailed:
                d = detailed[t]
                require(d["nodes"] == [
                    {"id": network.ids[n], "grade": network.grades[n], "componentId": f"c-{2*i}-{j}",
                     "barId": memberships[t].get(frozenset(network.ids[p] for p in group))}
                    for j, group in enumerate(expected_groups) for n in group
                ] and d["edges"] == [[network.ids[a], network.ids[b]] for a, b in sorted(graph.edges)]
                    and (d["windowStartIndex"], d["windowEndIndex"]) == (lo, hi), "Snapshot has no source evidence")
        layers, arrows = filtration(partitions)
        exact = persistence(map(len, layers), arrows)
        require(event_scale["events"] == event_rows(layers, arrows, start), "Structure events have no source evidence")
        require(colors[r]["barCount"] == len(exact), "Invalid number of observation intervals")
        if verified:
            require(Counter((p["birthStep"], limit if p["deathStepExclusive"] is None else p["deathStepExclusive"])
                            for p in colors[r]["paths"]) == Counter((b.birth, b.stop) for b in exact),
                    "Colored paths disagree with exact H0")
    return analysis


def publish(source, destination, network):
    analysis = check(source, network)
    release = destination / analysis["analysisId"] / analysis["resultVersion"]
    release.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=release.parent) as temp:
        stage = Path(temp) / "release"
        stage.mkdir()
        for name in ("analysis", *TABLES):
            file = name + ".json"
            (stage / file).write_bytes((source / file).read_bytes())
        try:
            stage.rename(release)
        except OSError:
            if not release.is_dir():
                raise
            require(all(file.read_bytes() == (release / file.name).read_bytes() for file in stage.iterdir()),
                    "Algorithm release version already has different contents")
        index = destination / "index.json"
        catalog = read_json(index) if index.exists() else {"analyses": []}
        validate("catalog", catalog)
        entries = {row["analysisId"]: row for row in catalog["analyses"]}
        entries[analysis["analysisId"]] = analysis
        marker = Path(temp) / "index.json"
        write_json(marker, {"analyses": [entries[key] for key in sorted(entries)]})
        marker.replace(index)
    return release
