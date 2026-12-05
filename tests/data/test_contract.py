from copy import deepcopy
from datetime import timedelta

import pytest
from jsonschema import Draft7Validator

from algorithm.contract import ROOT, SCHEMA, index_at, read_dataset, read_json, time_at, validate_dataset

FIXTURE = ROOT / "tests" / "data" / "fixtures" / "minimal"


def test_fixture_and_empty_tables():
    Draft7Validator.check_schema(SCHEMA)
    manifest, tables = read_dataset(FIXTURE)
    assert manifest["source"] == manifest["generationStatus"] == "fixture"
    assert tables["students"]["rows"] == tables["contacts"]["rows"] == []


def test_empty_dataset():
    manifest, _ = read_dataset(FIXTURE)
    validate_dataset({**manifest, "availableTables": []}, {})


def test_time_conversion():
    manifest, _ = read_dataset(FIXTURE)
    assert time_at(manifest, 1) - time_at(manifest, 0) == timedelta(seconds=60)
    assert time_at(manifest, 1).isoformat() == manifest["endTime"]
    assert index_at(manifest, manifest["endTime"]) == 1
    with pytest.raises(ValueError, match="outside"):
        time_at(manifest, 2)
    with pytest.raises(ValueError, match="sampling grid"):
        index_at(manifest, "2026-01-01T11:00:01+08:00")


@pytest.mark.parametrize("field,value", [
    ("source", "real"),
    ("generationStatus", "generated"),
    ("sampleIntervalSeconds", 0),
    ("startTime", "2026-01-01T03:00:00+00:00"),
    ("endTime", "2026-01-01T11:01:30+08:00"),
    ("seed", float("inf")),
])
def test_invalid_manifest(field, value):
    manifest, tables = read_dataset(FIXTURE)
    with pytest.raises(ValueError):
        validate_dataset({**manifest, field: value}, tables)


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", '{"x":1,"x":2}'])
def test_rejects_nonstandard_json(tmp_path, value):
    document = tmp_path / "invalid.json"
    document.write_text(value, encoding="utf-8")
    with pytest.raises(ValueError):
        read_json(document)


def test_dataset_version_and_cross_references():
    manifest, tables = read_dataset(FIXTURE)
    invalid = deepcopy(tables)
    invalid["contacts"]["datasetVersion"] = "2.0.0"
    with pytest.raises(ValueError, match="datasetVersion"):
        validate_dataset(manifest, invalid)

    invalid = deepcopy(tables)
    invalid["contacts"]["rows"] = [{
        "canteenId": "fixture-canteen", "floorId": "fixture-floor", "timeIndex": 0,
        "sourceId": "fixture-a", "targetId": "fixture-b",
    }]
    with pytest.raises(ValueError, match="endpoints"):
        validate_dataset(manifest, invalid)
    invalid["students"]["rows"] = [
        {"id": "fixture-a", "grade": "year1"}, {"id": "fixture-b", "grade": "year2"},
    ]
    validate_dataset(manifest, invalid)


def test_no_recommended_scale_is_valid():
    manifest, tables = read_dataset(FIXTURE)
    manifest["availableTables"].append("resolutions")
    tables["resolutions"] = {
        **{key: manifest[key] for key in ("schemaVersion", "datasetId", "datasetVersion")},
        "kind": "resolutions", "origin": "computed", "rows": [{
            "scope": {"canteenId": None, "floorId": None, "periodId": None, "grades": [],
                      "startIndex": 0, "endIndex": 1},
            "alignment": "centered", "algorithmVersion": "0.0.1",
            "candidates": [], "recommendedDurationSeconds": None,
        }],
    }
    validate_dataset(manifest, tables)
    tables["resolutions"]["rows"][0]["recommendedDurationSeconds"] = 60
    with pytest.raises(ValueError, match="not a candidate"):
        validate_dataset(manifest, tables)


def test_empty_snapshot_and_bridge_only_interval():
    manifest, tables = read_dataset(FIXTURE)
    context = {
        "scope": {"canteenId": "fixture-canteen", "floorId": "fixture-floor", "periodId": None,
                  "grades": [], "startIndex": 0, "endIndex": 1},
        "window": {"durationSeconds": 60, "alignment": "centered"},
        "algorithmVersion": "0.0.1",
    }
    identity = {key: manifest[key] for key in ("schemaVersion", "datasetId", "datasetVersion")}
    manifest["availableTables"].extend(["snapshots", "barcodes"])
    tables["snapshots"] = {
        **identity, "kind": "snapshots", "origin": "computed", "rows": [
            {**context, "timeIndex": 0, "nodes": [], "edges": [], "windowContactNodeCount": 0},
        ],
    }
    tables["barcodes"] = {
        **identity, "kind": "barcodes", "origin": "computed", "rows": [
            {**context, "intervalId": "fixture-interval", "birthStep": 1, "deathStepExclusive": 2,
             "samples": [], "events": []},
        ],
    }
    validate_dataset(manifest, tables)
    tables["barcodes"]["rows"][0]["samples"].append({"timeIndex": 1, "components": []})
    with pytest.raises(ValueError, match="Sample outside interval"):
        validate_dataset(manifest, tables)
