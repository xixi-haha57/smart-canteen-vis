from copy import deepcopy
from itertools import combinations
from math import dist

import pytest

from algorithm.contract import read_json, validate_dataset
from algorithm.simulation.engine import BASE_SCENARIOS, Window
from algorithm.simulation.export import generate
from algorithm.simulation.space import nearby
from scripts.publish_data import write_json
from scripts.simulate import DEFAULT_CONFIG, publish_scenarios


@pytest.fixture(scope="module")
def config():
    value = read_json(DEFAULT_CONFIG)
    value.update(studentCount=50, durationSeconds=900, windowsPerCanteen=3, areasPerCanteen=1,
                 seatsPerCanteen=3, diningSeconds=[90, 140], gradePeaksSeconds=[210, 235, 270, 300],
                 normalSpreadSeconds=65)
    value["release"] = {"share": 0.9, "second": 250, "spreadSeconds": 20}
    value["closure"] = {"canteen": 1, "windows": [1, 2], "startSecond": 280, "endSecond": 500}
    value["stagger"] = {"share": 0.8, "offsetsSeconds": [-75, 75]}
    return value


@pytest.fixture(scope="module")
def runs(config):
    return {name: generate(config, name, "1.0.0") for name in BASE_SCENARIOS}


@pytest.mark.parametrize("name", BASE_SCENARIOS)
def test_all_scenarios_validate(name, runs):
    manifest, tables, summary = runs[name]
    validate_dataset(manifest, tables)
    assert summary["students"] == summary["entered"] == 50
    assert summary["departed"] + summary["unfinished"] == 50
    assert summary["waitSamples"] > 0
    assert summary["contacts"] > 0


def test_scenarios_share_profiles_and_interventions_change_behavior(runs):
    fields = ("id", "grade", "canteenId", "windowPreference", "areaPreference", "diningSeconds")
    profiles = [tuple(tuple(row[k] for k in fields) for row in tables["students"]["rows"])
                for _, tables, _ in runs.values()]
    assert all(profile == profiles[0] for profile in profiles)
    release = runs["class_release"][1]["students"]["rows"]
    stagger = runs["staggered_lunch"][1]["students"]["rows"]
    assert any(row["staggerSeconds"] for row in stagger)
    assert all(a["arrivalSecond"] + b["staggerSeconds"] == b["arrivalSecond"] for a, b in zip(release, stagger))
    closed = runs["window_closure"][1]["queues"]["rows"]
    assert any(not row["open"] for row in closed)
    assert all(row["queueCount"] == 0 and row["estimatedWaitSeconds"] is None for row in closed if not row["open"])
    assert runs["window_closure"][2]["rerouted"] > 0


def test_fixed_seed_and_changed_seed(config, runs):
    reference = runs["normal_lunch"][:2]
    assert generate(config, "normal_lunch", "1.0.0")[:2] == reference
    changed = generate({**config, "seed": config["seed"] + 1}, "normal_lunch", "1.0.0")
    assert changed[1]["students"] != reference[1]["students"]


def test_spatial_grid_matches_brute_force_with_isolated_nodes(runs):
    tables = runs["class_release"][1]
    actual = {}
    for row in tables["contacts"]["rows"]:
        key = (row["canteenId"], row["floorId"], row["timeIndex"])
        actual.setdefault(key, set()).add((row["sourceId"], row["targetId"]))
    isolated = False
    for frame in tables["spatialFrames"]["rows"]:
        key = (frame["canteenId"], frame["floorId"], frame["timeIndex"])
        expected = {tuple(sorted((a[0], b[0]))) for a, b in combinations(frame["nodes"], 2)
                    if dist(a[1:3], b[1:3]) <= 1.5}
        assert expected == actual.get(key, set())
        isolated |= any(node[0] not in {student for edge in expected for student in edge} for node in frame["nodes"])
    assert isolated
    assert set(nearby([("a", 0, 0), ("b", 1.5, 0), ("c", -1.5001, 0)], 1.5)) == {("a", "b")}


def test_waiting_and_end_of_horizon_are_explicit(runs):
    tables = runs["class_release"][1]
    assert any(node[3] == "waiting-seat" for row in tables["spatialFrames"]["rows"] for node in row["nodes"])
    assert any(row["finalStatus"] == "unfinished" for row in tables["students"]["rows"])
    assert all(row["occupiedSeats"] <= row["seatCapacity"] for row in tables["preview"]["rows"])


def test_window_estimate_uses_only_queue_and_expected_service():
    window = Window({"serviceSeconds": [5, 15]})
    assert window.estimate() == 0
    window.queue.extend(["a", "b"])
    window.serving = "c"
    assert window.estimate() == 25
    window.opened = False
    assert window.estimate() is None


def test_publishes_multiple_immutable_scenarios(runs, tmp_path):
    destination = tmp_path / "public"
    sources = []
    for name in ("normal_lunch", "class_release"):
        manifest, tables, _ = runs[name]
        path = tmp_path / name
        path.mkdir()
        write_json(path / "manifest.json", manifest)
        for kind, table in tables.items():
            write_json(path / f"{kind}.json", table)
        sources.append(path)
    publish_scenarios(sources, destination)
    catalog = read_json(destination / "scenarios.json")
    assert [row["datasetId"] for row in catalog["scenarios"]] == ["normal_lunch", "class_release"]
    assert read_json(destination / "manifest.json")["datasetId"] == "normal_lunch"
    assert (destination / "class_release" / "1.0.0" / "spatialFrames.json").exists()


@pytest.mark.parametrize(("kind", "message"), [
    ("preview", "contact counts"),
    ("spatialFrames", "Invalid spatial position"),
    ("contacts", "Contacts disagree with spatial distance"),
    ("queues", "Window series disagrees"),
])
def test_mutated_geometry_and_telemetry_are_rejected(runs, kind, message):
    manifest, source, _ = runs["normal_lunch"]
    tables = deepcopy(source)
    rows = tables[kind]["rows"]
    if kind == "preview":
        rows[0]["contactEdges"] += 1
    elif kind == "spatialFrames":
        next(frame for frame in rows if frame["nodes"])["nodes"][0][1] = -1
    elif kind == "contacts":
        rows.pop()
    else:
        rows[0]["estimatedWaitSeconds"] += 1
    with pytest.raises(ValueError, match=message):
        validate_dataset(manifest, tables)


@pytest.mark.parametrize("kind", ["occupancy", "traffic", "queues"])
def test_rejects_incomplete_or_incorrect_service_data(runs, kind):
    manifest, source, _ = runs["normal_lunch"]
    tables = deepcopy(source)
    samples = tables[kind]["rows"]
    if kind == "traffic":
        samples.remove(next(row for row in samples if row["floorId"] is None))
    elif kind == "occupancy":
        samples.pop()
    else:
        samples[0]["serviceCapacityPerMinute"] += 1
    with pytest.raises(ValueError, match="Incomplete simulation time series|Window series disagrees"):
        validate_dataset(manifest, tables)
