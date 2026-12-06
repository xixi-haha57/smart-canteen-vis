"""Validate the shared static dataset contract before publication."""

import json
import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from jsonschema import Draft7Validator

from algorithm.observations import validate_dining_events, validate_traffic
from algorithm.simulation.verify import verify_simulation

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "data" / "contract.schema.json").read_text(encoding="utf-8"))
ZONE = ZoneInfo("Asia/Shanghai")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    def reject(value):
        raise ValueError(f"Non-finite JSON constant: {value}")

    def unique_keys(pairs):
        mapping = dict(pairs)
        require(len(mapping) == len(pairs), "Duplicate JSON object key")
        return mapping

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject, object_pairs_hook=unique_keys)


def validate_document(kind, document):
    def check_finite(value):
        if isinstance(value, float):
            require(math.isfinite(value), "Non-finite JSON number")
        elif isinstance(value, dict):
            for item in value.values():
                check_finite(item)
        elif isinstance(value, list):
            for item in value:
                check_finite(item)

    check_finite(document)
    validator = Draft7Validator(
        {**SCHEMA, "$ref": f"#/definitions/{kind}"},
        format_checker=Draft7Validator.FORMAT_CHECKER,
    )
    error = next(validator.iter_errors(document), None)
    if error:
        raise ValueError(f"{kind} {error.json_path}: {error.message}")


def campus_time(timestamp):
    instant = datetime.fromisoformat(timestamp)
    require(instant.utcoffset() == instant.astimezone(ZONE).utcoffset(), "Invalid campus time offset")
    return instant


def last_index(manifest):
    elapsed = campus_time(manifest["endTime"]) - campus_time(manifest["startTime"])
    microseconds = elapsed // timedelta(microseconds=1)
    count, remainder = divmod(microseconds, manifest["sampleIntervalSeconds"] * 1_000_000)
    require(count >= 0 and not remainder, "Dataset range must align with the sampling interval")
    return count


def time_at(manifest, index):
    require(type(index) is int and 0 <= index <= last_index(manifest), "Sample index outside the dataset")
    return campus_time(manifest["startTime"]) + timedelta(seconds=index * manifest["sampleIntervalSeconds"])


def index_at(manifest, timestamp):
    elapsed = campus_time(timestamp) - campus_time(manifest["startTime"])
    index, remainder = divmod(elapsed // timedelta(microseconds=1), manifest["sampleIntervalSeconds"] * 1_000_000)
    require(not remainder and 0 <= index <= last_index(manifest), "Timestamp outside the sampling grid")
    return index


def read_dataset(directory):
    manifest = read_json(directory / "manifest.json")
    validate_document("manifest", manifest)
    tables = {kind: read_json(directory / f"{kind}.json") for kind in manifest["availableTables"]}
    validate_dataset(manifest, tables)
    return manifest, tables


def validate_dataset(manifest, tables):
    validate_document("manifest", manifest)
    require(set(manifest["availableTables"]) == tables.keys(), "Manifest does not match the supplied tables")
    require((manifest["source"] == "fixture") == (manifest["generationStatus"] == "fixture"), "Inconsistent fixture labels")
    require(manifest["source"] != "anonymous-statistics" or manifest["seed"] is None, "Statistics cannot have a simulation seed")
    end = last_index(manifest)
    for kind, table in tables.items():
        validate_document(kind, table)
        for field in ("schemaVersion", "datasetId", "datasetVersion"):
            require(table[field] == manifest[field], f"{kind} has a different {field}")

    def rows(kind):
        return tables.get(kind, {}).get("rows", [])

    def unique(items, field):
        lookup = {item[field]: item for item in items}
        require(len(lookup) == len(items), f"Duplicate identifier: {field}")
        return lookup

    def check_range(start, stop):
        require(0 <= start <= stop <= end, "Invalid time index range")

    canteens = unique(rows("canteens"), "id")
    students = unique(rows("students"), "id")
    periods = unique(manifest["periods"], "id")
    for period in periods.values():
        check_range(period["startIndex"], period["endIndex"])

    all_places = [*canteens.values()]
    floors = {}
    for canteen in canteens.values():
        for floor in canteen["floors"]:
            floors[canteen["id"], floor["id"]] = floor
            all_places.extend([floor, *floor["areas"], *floor["windows"]])
    unique(all_places, "id")

    def floor_for(row):
        floor = floors.get((row["canteenId"], row["floorId"]))
        require(floor is not None, "Unknown canteen or floor")
        return floor

    def check_edges(edges, nodes):
        seen = set()
        for edge in edges:
            source, target = edge["sourceId"], edge["targetId"]
            key = tuple(sorted((source, target)))
            require(source != target and source in nodes and target in nodes, "Invalid contact endpoints")
            require(key not in seen, "Duplicate undirected contact")
            seen.add(key)

    contacts_by_sample = {}
    occupancy, queues, traffic = {}, {}, {}
    for kind in ("contacts", "occupancy", "queues", "traffic"):
        seen = set()
        for row in rows(kind):
            index = row["timeIndex"]
            check_range(index, index)
            key = (row["canteenId"], row["floorId"], index)
            if kind == "traffic" and row["floorId"] is None:
                require(row["canteenId"] in canteens, "Unknown traffic canteen")
                require(key not in traffic, "Duplicate sample in traffic")
                traffic[key] = row
                continue
            floor = floor_for(row)
            if kind == "contacts":
                contacts_by_sample.setdefault(key, []).append(row)
                continue
            if kind == "occupancy":
                area = next((area for area in floor["areas"] if area["id"] == row["areaId"]), None)
                require(area is not None, "Unknown dining area")
                require(row["diningCount"] <= row["presentCount"], "Dining count exceeds presence")
                require(row["occupiedSeats"] <= min(area["capacity"], row["presentCount"]), "Invalid seat occupancy")
                key += (row["areaId"],)
                if "seatOccupancyRate" in row:
                    rate = row["seatOccupancyRate"]
                    expected = row["occupiedSeats"] / area["capacity"] if area["capacity"] else None
                    require((rate is None if expected is None else rate is not None and
                             math.isclose(rate, expected, rel_tol=0, abs_tol=1e-9)), "Invalid seat occupancy rate")
                occupancy[key] = row
            if kind == "queues":
                require(any(window["id"] == row["windowId"] for window in floor["windows"]), "Unknown service window")
                key += (row["windowId"],)
                queues[key] = row
            if kind == "traffic":
                traffic[key] = row
            require(key not in seen, f"Duplicate sample in {kind}")
            seen.add(key)
    for edges in contacts_by_sample.values():
        check_edges(edges, students)
    validate_traffic(traffic, queues, canteens, manifest["schemaVersion"], "diningEvents" in tables, require)
    if "diningEvents" in tables:
        validate_dining_events(rows("diningEvents"), students, floors, end, traffic, queues, occupancy, require)

    def check_scope(scope):
        check_range(scope["startIndex"], scope["endIndex"])
        require(scope["canteenId"] is None or scope["canteenId"] in canteens, "Unknown filter canteen")
        if scope["floorId"] is not None:
            floor_for(scope)
        if scope["periodId"] is not None:
            period = periods.get(scope["periodId"])
            require(period is not None, "Unknown filter period")
            require(period["startIndex"] <= scope["startIndex"] <= scope["endIndex"] <= period["endIndex"],
                    "Filter range falls outside the period")

    # Index observed times by edge and place, so validation need not rebuild snapshot graphs.
    observed = defaultdict(lambda: defaultdict(list))
    for (canteen, floor, index), edges in (contacts_by_sample.items() if rows("snapshots") else ()):
        for edge in edges:
            endpoints = tuple(sorted((edge["sourceId"], edge["targetId"])))
            for place in ((canteen, floor), (canteen, None), (None, None)):
                observed[endpoints][place].append(index)
    for locations in observed.values():
        for times in locations.values():
            times.sort()

    components, barcode_events = defaultdict(set), []
    for kind in ("resolutions", "barcodes", "snapshots"):
        seen = set()
        for row in rows(kind):
            scope = row["scope"]
            check_scope(scope)
            start, stop = scope["startIndex"], scope["endIndex"]
            context = (
                scope["canteenId"], scope["floorId"], scope["periodId"], tuple(sorted(scope["grades"])),
                start, stop, row["algorithmVersion"],
            )
            if kind == "resolutions":
                key = (*context, row["alignment"])
                require(key not in seen, "Duplicate resolution context")
                seen.add(key)
                candidates = unique(row["candidates"], "durationSeconds")
                selected = row["recommendedDurationSeconds"]
                require(selected is None or selected in candidates, "Recommended duration is not a candidate")
                continue
            window = row["window"]
            context += (window["alignment"], window["durationSeconds"])
            key = (*context, row["timeIndex"] if kind == "snapshots" else row["intervalId"])
            require(key not in seen, f"Duplicate result in {kind}")
            seen.add(key)
            allowed_nodes = {identifier for identifier, student in students.items()
                             if not scope["grades"] or student["grade"] in scope["grades"]}
            if kind == "snapshots":
                nodes = set(row["nodes"])
                require(start <= row["timeIndex"] <= stop, "Snapshot lies outside its scope")
                require(nodes <= allowed_nodes, "Snapshot includes nodes outside its filter")
                check_edges(row["edges"], nodes)
                index = row["timeIndex"]
                interval = manifest["sampleIntervalSeconds"]
                duration = window["durationSeconds"]
                if window["alignment"] == "centered":
                    radius = duration // (2 * interval)
                    first = index - radius
                    last = index + (duration - 1) // (2 * interval)
                else:
                    first = index - (duration - 1) // interval
                    last = index
                first, last = max(start, first), min(stop, last)
                for edge in row["edges"]:
                    endpoints = tuple(sorted((edge["sourceId"], edge["targetId"])))
                    times = observed[endpoints].get((scope["canteenId"], scope["floorId"]), ())
                    require(bisect_left(times, first) < bisect_right(times, last),
                            "Snapshot edge has no contact inside its window and scope")
                contact_nodes = {edge[field] for edge in row["edges"] for field in ("sourceId", "targetId")}
                require(row["windowContactNodeCount"] == len(contact_nodes), "Incorrect window contact count")
            else:
                birth, death = row["birthStep"], row["deathStepExclusive"]
                limit = 2 * (stop - start) + 1
                require(birth < limit and (death is None or birth < death <= limit), "Invalid zigzag interval")
                for sample in unique(row["samples"], "timeIndex").values():
                    index = sample["timeIndex"]
                    step = 2 * (index - start)
                    require(start <= index <= stop and birth <= step < (death or limit), "Sample outside interval")
                    for component in unique(sample["components"], "componentId").values():
                        require(set(component["memberIds"]) <= allowed_nodes, "Component members outside its filter")
                        components[context, index].add(component["componentId"])
                for event in row["events"]:
                    require(start < event["timeIndex"] <= stop, "Event needs two samples inside its scope")
                    barcode_events.append((context, event))

    for context, event in barcode_events:
        index = event["timeIndex"]
        require(set(event["fromComponentIds"]) <= components[context, index - 1]
                and set(event["toComponentIds"]) <= components[context, index],
                "Barcode event references unavailable components")

    evidence = {
        kind: {(row["canteenId"], row["floorId"], row["timeIndex"]) for row in rows(kind)}
        for kind in ("traffic", "occupancy", "queues")
    }
    for row in rows("recommendations"):
        start, stop = map(campus_time, (row["targetStartTime"], row["targetEndTime"]))
        generated = campus_time(row["generatedAt"])
        require(generated <= start < stop, "Invalid recommendation horizon")
        require(row["periodId"] is None or row["periodId"] in periods, "Unknown recommendation period")
        require(row["canteenId"] in canteens and row["basis"], "Recommendation requires supporting observations")
        for basis in row["basis"]:
            index = basis["timeIndex"]
            require((row["canteenId"], basis["floorId"], index) in evidence[basis["table"]], "Missing recommendation evidence")
            require(time_at(manifest, index) <= generated, "Recommendation uses future evidence")

    if "simulation" in manifest:
        verify_simulation(manifest, tables, end, require)
