from pathlib import Path

import pytest

from algorithm.contract import read_dataset, validate_dataset


FIXTURE = Path(__file__).parent / "fixtures" / "minimal"
PLACE = {"canteenId": "fixture-canteen", "floorId": "fixture-floor"}
EDGE = {"sourceId": "student-a", "targetId": "student-b"}


@pytest.fixture
def observations():
    manifest, tables = read_dataset(FIXTURE)
    tables["students"]["rows"] = [
        {"id": "student-a", "grade": "year1"}, {"id": "student-b", "grade": "year1"},
    ]
    tables["contacts"]["rows"] = [{**PLACE, **EDGE, "timeIndex": 1}]
    return manifest, tables


def add_result(observations, kind, row):
    manifest, tables = observations
    manifest["availableTables"].append(kind)
    tables[kind] = {
        **{key: manifest[key] for key in ("schemaVersion", "datasetId", "datasetVersion")},
        "kind": kind, "origin": "computed", "rows": [row],
    }


def context(duration, alignment):
    return {
        "scope": {**PLACE, "periodId": None, "grades": [], "startIndex": 0, "endIndex": 1},
        "algorithmVersion": "1.0.0", "window": {"alignment": alignment, "durationSeconds": duration},
    }


@pytest.mark.parametrize(("duration", "alignment", "time_index", "valid"), [
    (120, "centered", 0, False),  # Contact exactly at the exclusive upper endpoint.
    (121, "centered", 0, True),
    (120, "trailing", 0, False),  # Future contact cannot support a trailing window.
    (60, "trailing", 1, True),
])
def test_snapshot_edge_window_boundaries(observations, duration, alignment, time_index, valid):
    add_result(observations, "snapshots", {
        **context(duration, alignment), "timeIndex": time_index,
        "nodes": ["student-a", "student-b"], "edges": [EDGE], "windowContactNodeCount": 2,
    })
    if valid:
        validate_dataset(*observations)
    else:
        with pytest.raises(ValueError, match="no contact inside"):
            validate_dataset(*observations)


def test_barcode_event_resolves_components_at_adjacent_samples(observations):
    samples = [
        {"timeIndex": 0, "components": [
            {"componentId": "first", "memberIds": ["student-a"]},
            {"componentId": "second", "memberIds": ["student-b"]},
        ]},
        {"timeIndex": 1, "components": [{"componentId": "joined", "memberIds": ["student-a", "student-b"]}]},
    ]
    event = {"timeIndex": 1, "kind": "merge", "fromComponentIds": ["first", "second"], "toComponentIds": ["joined"]}
    add_result(observations, "barcodes", {
        **context(60, "trailing"), "intervalId": "interval", "birthStep": 0, "deathStepExclusive": None,
        "samples": samples, "events": [event],
    })
    validate_dataset(*observations)
    event["toComponentIds"] = ["first"]
    with pytest.raises(ValueError, match="unavailable components"):
        validate_dataset(*observations)
