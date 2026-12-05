import pytest

from algorithm.contract import ROOT, read_dataset, read_json
from scripts.publish_data import publish, write_json

FIXTURE = ROOT / "tests" / "data" / "fixtures" / "minimal"


def test_publication_rejects_fixtures(tmp_path):
    destination = tmp_path / "public"
    with pytest.raises(ValueError, match="Fixtures cannot"):
        publish(FIXTURE, destination)
    assert not destination.exists()


def test_publication_is_versioned_and_preserves_previous_release(tmp_path):
    # An empty synthetic export exists only in the test's temporary directory.
    source = tmp_path / "export"
    source.mkdir()
    manifest, _ = read_dataset(FIXTURE)
    manifest.update(source="synthetic", generationStatus="generated", availableTables=[], seed=42)
    write_json(source / "manifest.json", manifest)
    destination = tmp_path / "public"
    first = publish(source, destination)
    assert publish(source, destination) == first
    assert read_json(destination / "manifest.json") == manifest

    manifest["seed"] = 43
    write_json(source / "manifest.json", manifest)
    with pytest.raises(ValueError, match="already uses this version"):
        publish(source, destination)
    assert read_json(destination / "manifest.json")["seed"] == 42

    manifest["datasetVersion"] = "1.0.1"
    write_json(source / "manifest.json", manifest)
    assert publish(source, destination).name == "1.0.1"
    assert read_json(first / "manifest.json")["seed"] == 42
