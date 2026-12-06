"""Restore the checksummed Pages release using only the Python standard library."""

import argparse
import json
import re
from hashlib import file_digest
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "deploy-data" / "Smart_Canteen_Vis_Survey_Data.zip"
SCENES = {"normal_lunch", "class_release", "window_closure", "staggered_lunch", "survey_informed_lunch"}
TABLES = {"canteens", "students", "diningEvents", "traffic", "queues", "occupancy",
          "layouts", "spatialFrames", "contacts", "preview"}
SURVEY = "survey/campus_dining_survey_summary.json"
EXPERIMENTS = "experiments/1.0.0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(archive):
    expected = set()

    def read(path):
        require(re.fullmatch(r"[a-zA-Z0-9_.]+(?:/[a-zA-Z0-9_.]+)*\.json", path)
                and not {".", ".."}.intersection(path.split("/")), f"Invalid release path: {path}")
        expected.add(f"data/{path}")
        return json.loads(archive.read(f"data/{path}"))

    catalog = read("scenarios.json")["scenarios"]
    scenes = {entry["datasetId"]: entry["datasetVersion"] for entry in catalog}
    require(len(catalog) == len(SCENES) and scenes.keys() == SCENES, "Expected five active scenarios")
    default = read("manifest.json")
    require(scenes.get(default["datasetId"]) == default["datasetVersion"], "Inactive default scenario")
    for scene, version in scenes.items():
        prefix = f"{scene}/{version}"
        manifest = read(f"{prefix}/manifest.json")
        source = "survey-informed-synthetic" if scene == "survey_informed_lunch" else "synthetic"
        require((manifest["datasetId"], manifest["datasetVersion"], manifest["source"]) == (scene, version, source),
                f"Invalid scene manifest: {prefix}")
        if scene == default["datasetId"]:
            require(manifest == default, "Default manifest differs from active scenario")
        require(set(manifest["availableTables"]) == TABLES, f"Incomplete scene table list: {prefix}")
        for table in sorted(TABLES):
            payload = read(f"{prefix}/{table}.json")
            require((payload["datasetId"], payload["datasetVersion"], payload["kind"]) == (scene, version, table)
                    and payload["rows"], f"Invalid or empty scene table: {prefix}/{table}")

    scopes = set()
    for directory, count in (("zigzag", 14), (f"{EXPERIMENTS}/zigzag", 9)):
        analyses = read(f"{directory}/index.json")["analyses"]
        require(len(analyses) == count, f"Unexpected bundle count: {directory}")
        for scope in analyses:
            identity = scope["analysisId"], scope["resultVersion"]
            require(identity not in scopes and scenes.get(scope["datasetId"]) == scope["datasetVersion"],
                    f"Duplicate or inactive bundle: {identity}")
            scopes.add(identity)
            prefix = f"{directory}/{'/'.join(identity)}"
            require(read(f"{prefix}/analysis.json") == scope, f"Bundle index mismatch: {prefix}")
            for kind in ("barcodes", "events", "resolutions", "snapshots"):
                payload = read(f"{prefix}/{kind}.json")
                require((payload["analysisId"], payload["resultVersion"]) == identity,
                        f"Bundle version mismatch: {prefix}/{kind}")

    networks = read(f"{EXPERIMENTS}/networks.json")
    stagger = read(f"{EXPERIMENTS}/stagger.json")
    require(all(value["version"] == "1.0.0" and value["source"] == "synthetic"
                for value in (networks, stagger)), "Unexpected experiment provenance")
    for group in ("grades", "periods", "nodeModes", "zeroScoreAudit"):
        for scope in networks[group]:
            require((scope["analysisId"], scope["resultVersion"]) in scopes, f"Missing experiment bundle: {group}")
    require(len(stagger["pairs"]) == len({pair["seed"] for pair in stagger["pairs"]}) == 5,
            "Expected five distinct seed pairs")
    survey = read(SURVEY)
    require(survey["sample_size"] == 80 and survey["questions"], "Expected the 80-response survey aggregate")

    names = archive.namelist()
    require(len(names) == len(set(names)) and set(names) == expected | {"README.txt"},
            "Archive contains duplicate, missing or unreferenced files")
    return sorted(expected)


def restore(destination):
    checksum_file = ARCHIVE.with_suffix(".zip.sha256")
    expected, name = checksum_file.read_text(encoding="ascii").split()
    with ARCHIVE.open("rb") as file:
        digest = file_digest(file, "sha256").hexdigest()
    require(name == ARCHIVE.name and digest == expected, "Deployment archive SHA-256 mismatch")

    with ZipFile(ARCHIVE) as archive:
        files = validate(archive)
        relative_paths = {Path(name.removeprefix("data/")) for name in files}
        extra = {path.relative_to(destination) for path in destination.rglob("*")
                 if path.is_file()} - relative_paths - {Path("README.md")}
        require(not extra, "Destination contains files outside the release. Use a clean checkout or back them up first.")
        for name in files:
            target = destination / name.removeprefix("data/")
            require(not target.exists() or target.read_bytes() == archive.read(name),
                    f"Existing file differs from the release: {target}")
        for name in files:
            target = destination / name.removeprefix("data/")
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))

    print(f"SHA-256 {digest}")
    print(f"Verified and restored {len(files)} JSON files: 5 scenarios, 23 bundles, 5 seed pairs, 80 survey responses.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=ROOT / "frontend" / "public" / "data")
    try:
        restore(parser.parse_args().destination)
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"Deployment data: {error}\n")
