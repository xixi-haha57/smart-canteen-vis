from pathlib import Path

import pytest

from algorithm.contract import read_dataset, validate_dataset
from scripts.publish_data import publish, write_json


FIXTURE = Path(__file__).parent / "fixtures" / "minimal"
CANTEEN = "fixture-canteen"
FLOOR = "fixture-floor"


def add_table(manifest, tables, kind, rows):
    if kind not in manifest["availableTables"]:
        manifest["availableTables"].append(kind)
    tables[kind] = {
        **{key: manifest[key] for key in ("schemaVersion", "datasetId", "datasetVersion")},
        "kind": kind, "origin": "observations", "rows": rows,
    }


def traffic(index, present, entries=0, exits=0, *, canteen=CANTEEN, floor=FLOOR):
    return {
        "canteenId": canteen, "floorId": floor, "timeIndex": index,
        "presentCount": present, "entries": entries, "exits": exits,
    }


def queue(index, count):
    return {
        "canteenId": CANTEEN, "floorId": FLOOR, "timeIndex": index, "windowId": "window",
        "queueCount": count, "serviceCapacityPerMinute": 5, "estimatedWaitSeconds": None,
    }


def seats(index, present, diners, occupied, rate):
    return {
        "canteenId": CANTEEN, "floorId": FLOOR, "timeIndex": index, "areaId": "area",
        "presentCount": present, "diningCount": diners, "occupiedSeats": occupied,
        "seatOccupancyRate": rate,
    }


def event(index, order, kind, *, student="student-a", window=None, area=None, initial=None, floor=FLOOR):
    return {
        "canteenId": CANTEEN, "floorId": floor, "timeIndex": index, "order": order, "event": kind,
        "studentId": student, "windowId": window, "areaId": area, "initialState": initial,
    }


@pytest.fixture
def dataset():
    manifest, tables = read_dataset(FIXTURE)
    manifest.update(schemaVersion="1.1.0", endTime="2026-01-01T11:03:00+08:00")
    for table in tables.values():
        table["schemaVersion"] = manifest["schemaVersion"]
    floor = tables["canteens"]["rows"][0]["floors"][0]
    floor["areas"] = [{"id": "area", "label": "Test area", "capacity": 2}]
    floor["windows"] = [{"id": "window", "label": "Test window", "serviceCapacityPerMinute": 5}]
    tables["canteens"]["rows"].append({
        "id": "other", "label": "Other test canteen", "capacity": 0,
        "floors": [{"id": "other-floor", "label": "Other floor", "capacity": 0, "areas": [], "windows": []}],
    })
    tables["students"]["rows"] = [
        {"id": "student-a", "grade": "year1"}, {"id": "student-b", "grade": "year2"},
    ]
    return manifest, tables


def test_continuous_traffic_and_independent_canteens(dataset):
    manifest, tables = dataset
    samples = [traffic(0, 2), traffic(1, 2), traffic(2, 3, 3, 2), traffic(3, 0, 0, 3)]
    samples += [dict(row, floorId=None) for row in samples]
    samples += [traffic(0, 0, canteen="other", floor="other-floor"),
                traffic(1, 4, 4, canteen="other", floor="other-floor")]
    add_table(manifest, tables, "traffic", list(reversed(samples)))
    validate_dataset(manifest, tables)


def test_missing_indices_do_not_bridge_traffic(dataset):
    manifest, tables = dataset
    add_table(manifest, tables, "traffic", [traffic(0, 1), traffic(2, 9), traffic(3, 10, 1)])
    validate_dataset(manifest, tables)


@pytest.mark.parametrize(("samples", "error"), [
    ([traffic(0, 2), traffic(1, 3)], "conserve"),
    ([traffic(0, 2, floor=None), traffic(1, 3, floor=None)], "conserve"),
    ([traffic(0, 2), traffic(0, 3, floor=None)], "complete set of floor samples"),
    ([traffic(0, 2, 1)], "Initial traffic"),
    ([traffic(1, -1)], "less than the minimum"),
    ([traffic(1, 2, -1)], "less than the minimum"),
    ([traffic(1, 2, exits=-1)], "less than the minimum"),
    ([traffic(4, 2)], "time index range"),
    ([traffic(1, 2, canteen="missing", floor=None)], "Unknown traffic canteen"),
])
def test_invalid_traffic_is_rejected(dataset, samples, error):
    manifest, tables = dataset
    add_table(manifest, tables, "traffic", samples)
    with pytest.raises(ValueError, match=error):
        validate_dataset(manifest, tables)


@pytest.mark.parametrize(("row", "error"), [
    (seats(1, 3, 3, 3, 1), "Invalid seat occupancy$"),
    (seats(1, 1, 1, 1, 0.9), "Invalid seat occupancy rate"),
    (seats(1, 1, 1, 1, None), "Invalid seat occupancy rate"),
])
def test_capacity_and_rate(dataset, row, error):
    manifest, tables = dataset
    add_table(manifest, tables, "occupancy", [row])
    with pytest.raises(ValueError, match=error):
        validate_dataset(manifest, tables)


def test_zero_capacity_has_no_defined_rate(dataset):
    manifest, tables = dataset
    tables["canteens"]["rows"][0]["floors"][0]["areas"][0]["capacity"] = 0
    add_table(manifest, tables, "occupancy", [seats(1, 0, 0, 0, None)])
    validate_dataset(manifest, tables)


def test_queue_cannot_exceed_observed_presence(dataset):
    manifest, tables = dataset
    add_table(manifest, tables, "traffic", [traffic(1, 1, floor=None)])
    add_table(manifest, tables, "queues", [queue(1, 2)])
    with pytest.raises(ValueError, match="Queue counts exceed"):
        validate_dataset(manifest, tables)


def test_queue_requires_presence_source(dataset):
    manifest, tables = dataset
    add_table(manifest, tables, "queues", [queue(1, 1)])
    with pytest.raises(ValueError, match="matching presence"):
        validate_dataset(manifest, tables)


@pytest.fixture
def event_dataset(dataset):
    manifest, tables = dataset
    events = [
        event(0, 0, "initial", initial="present"),
        event(1, 0, "choose-window", window="window"),
        event(1, 1, "start-queue", window="window"),
        event(2, 0, "start-service", window="window"),
        event(2, 1, "seek-seat"),
        event(2, 2, "start-dining", area="area"),
        event(3, 0, "enter", student="student-b"),
        event(3, 1, "end-dining"),
        event(3, 2, "exit"),
    ]
    add_table(manifest, tables, "diningEvents", list(reversed(events)))
    add_table(manifest, tables, "traffic", [traffic(0, 1, floor=None), traffic(1, 1, floor=None),
                                             traffic(2, 1, floor=None), traffic(3, 1, 1, 1, floor=None)])
    add_table(manifest, tables, "queues", [queue(1, 1), queue(2, 0)])
    add_table(manifest, tables, "occupancy", [seats(2, 1, 1, 1, 0.5), seats(3, 0, 0, 0, 0)])
    return manifest, tables


def test_ordered_dining_events_and_observations(event_dataset):
    validate_dataset(*event_dataset)


def test_floor_transfer_preserves_canteen_presence(dataset):
    manifest, tables = dataset
    floors = tables["canteens"]["rows"][0]["floors"]
    floors.append({"id": "upper", "label": "Upper", "capacity": 0, "areas": [], "windows": []})
    add_table(manifest, tables, "diningEvents", [
        event(0, 0, "initial", initial="present"), event(1, 0, "move-floor", floor="upper"),
    ])
    add_table(manifest, tables, "traffic", [
        traffic(0, 1), traffic(1, 0, exits=1),
        traffic(0, 0, floor="upper"), traffic(1, 1, entries=1, floor="upper"),
        traffic(0, 1, floor=None), traffic(1, 1, floor=None),
    ])
    validate_dataset(manifest, tables)


@pytest.mark.parametrize(("kind", "index", "field", "value", "error"), [
    ("traffic", 3, "entries", 2, "does not conserve"),
    ("queues", 1, "queueCount", 0, "Queue disagrees"),
    ("occupancy", 2, "seatOccupancyRate", 1, "Invalid seat occupancy rate"),
    ("occupancy", 2, "occupiedSeats", 0, "Invalid seat occupancy rate"),
    ("occupancy", 3, "presentCount", 1, "Seat occupancy disagrees"),
    ("diningEvents", 0, "initialState", None, "Invalid initial"),
    ("diningEvents", 0, "studentId", "unknown", "Unknown student"),
    ("diningEvents", 0, "timeIndex", 4, "outside the sampling grid"),
    ("diningEvents", 1, "order", 0, "Duplicate dining event order"),
    ("diningEvents", 2, "areaId", "missing", "requires a seating area"),
])
def test_invalid_dining_log_or_aggregates(event_dataset, kind, index, field, value, error):
    manifest, tables = event_dataset
    row = next(row for row in tables[kind]["rows"] if row["timeIndex"] == index)
    row[field] = value
    with pytest.raises(ValueError, match=error):
        validate_dataset(manifest, tables)


def test_inconsistent_events_cannot_be_published(event_dataset, tmp_path):
    manifest, tables = event_dataset
    manifest.update(source="synthetic", generationStatus="generated", seed=12)
    last = tables["traffic"]["rows"][-1]
    last.update(entries=0, exits=0)  # Still conserves presence by net count.
    source, destination = tmp_path / "export", tmp_path / "public"
    source.mkdir()
    write_json(source / "manifest.json", manifest)
    for kind, table in tables.items():
        write_json(source / f"{kind}.json", table)
    with pytest.raises(ValueError, match="Traffic disagrees"):
        publish(source, destination)
    assert not destination.exists()


def test_11_synthetic_requires_a_seed(dataset):
    manifest, tables = dataset
    manifest.update(source="synthetic", generationStatus="generated")
    with pytest.raises(ValueError, match="seed"):
        validate_dataset(manifest, tables)


def test_legacy_and_11_tables_cannot_mix(dataset):
    manifest, tables = dataset
    tables["students"]["schemaVersion"] = "1.0.0"
    with pytest.raises(ValueError, match="different schemaVersion"):
        validate_dataset(manifest, tables)
