"""Package only indexed synthetic data and validate a clean ZIP extraction."""

import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from algorithm.contract import ROOT, read_dataset, read_json, require, validate_document
from algorithm.zigzag.network import Network
from algorithm.zigzag.release import TABLES, check, validate
from jsonschema import Draft7Validator


def active_files(root):
    catalog = read_json(root / "scenarios.json")
    validate_document("scenarioCatalog", catalog)
    release = read_json(root / "manifest.json")
    sources = {row["datasetId"]: row["datasetVersion"] for row in catalog["scenarios"]}
    files = [root / "scenarios.json", root / "manifest.json"]
    require(sources.get(release["datasetId"]) == release["datasetVersion"], "Root release is not active")
    for scene, version in sources.items():
        source = root / scene / version
        manifest = read_json(source / "manifest.json")
        require(manifest["source"] in {"synthetic", "survey-informed-synthetic"} and (scene, version) ==
                (manifest["datasetId"], manifest["datasetVersion"]), "Invalid scene identity")
        if scene == release["datasetId"]:
            require(manifest == release, "Root manifest differs from its active scene")
        files.extend(source / f"{name}.json" for name in ("manifest", *manifest["availableTables"]))
    bundles = []
    experiment = root / "experiments" / "1.0.0"
    for directory in (root / "zigzag", experiment / "zigzag"):
        index = directory / "index.json"
        data = read_json(index)
        validate("catalog", data)
        files.append(index)
        for entry in data["analyses"]:
            scene = entry["datasetId"]
            require(sources.get(scene) == entry["datasetVersion"], "Bundle points at an inactive scenario")
            bundle = directory / entry["analysisId"] / entry["resultVersion"]
            require(read_json(bundle / "analysis.json") == entry, "Bundle metadata disagrees with index")
            bundles.append((bundle.relative_to(root), scene))
            files.extend(bundle / f"{name}.json" for name in ("analysis", *TABLES))
    schema = read_json(ROOT / "data" / "experiments.schema.json")
    for kind in ("networks", "stagger"):
        path = experiment / f"{kind}.json"
        payload = read_json(path)
        Draft7Validator({**schema, "$ref": f"#/definitions/{kind}"}).validate(payload)
        require(payload["version"] == experiment.name, "Experiment version differs")
        files.append(path)
    survey = root / "survey" / "campus_dining_survey_summary.json"
    if "survey_informed_lunch" in sources or survey.exists():
        schema = read_json(ROOT / "data" / "survey.schema.json")
        Draft7Validator({**schema, "$ref": "#/definitions/survey"}).validate(read_json(survey))
        files.append(survey)
    return files, sources, bundles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = ROOT / "frontend" / "public" / "data"
    files, sources, bundles = active_files(source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="canteen-restore-") as temp:
        staging = Path(temp)
        archive_path = staging / "data.zip"
        with ZipFile(archive_path, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
            for file in files:
                archive.write(file, "data/" + file.relative_to(source).as_posix())
            archive.writestr("README.txt", "Smart Canteen Vis | Synthetic campus data\n"
                "Restore the data/ directory to frontend/public/ in a clean checkout.\n"
                "Preserve earlier releases separately. Build the frontend after restoring.\n"
                "See docs/MEMBER_HANDOVER.md for prerequisites and deployment.\n")
        with ZipFile(archive_path) as archive:
            require(archive.testzip() is None, "ZIP checksum failure")
            archive.extractall(staging)
        recovered = staging / "data"
        active_files(recovered)
        for file in files:
            require(file.read_bytes() == (recovered / file.relative_to(source)).read_bytes(), "Recovered file differs")
        networks = {}
        for scene, version in sources.items():
            directory = recovered / scene / version
            read_dataset(directory)
            networks[scene] = Network(directory)
            print(f"Restored and validated {scene} {version}", flush=True)
        for path, scene in bundles:
            check(recovered / path, networks[scene])
        content = archive_path.read_bytes()
        with args.output.open("xb") as stream:
            stream.write(content)
        print(f"{len(files)} JSON + 1 README, {len(bundles)} algorithm bundles, {len(content)} bytes")
        print(f"SHA-256 {sha256(content).hexdigest()}", flush=True)


if __name__ == "__main__":
    main()
