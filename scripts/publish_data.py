"""Publish an immutable dataset and atomically advance the frontend manifest."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from algorithm.contract import ROOT, read_dataset, require


def write_json(path, data):
    compact = len(data.get("rows", ())) > 1000
    text = json.dumps(data, ensure_ascii=False, allow_nan=False,
                      indent=None if compact else 2, separators=(",", ":") if compact else None)
    path.write_text(text + "\n", encoding="utf-8")


def publish(source, destination, *, activate=True):
    manifest, tables = read_dataset(source)
    require(manifest["source"] != "fixture", "Fixtures cannot replace the published dataset")
    release = destination / manifest["datasetId"] / manifest["datasetVersion"]
    release.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=release.parent) as temp:
        staging = Path(temp) / "release"
        staging.mkdir()
        write_json(staging / "manifest.json", manifest)
        for kind, table in tables.items():
            write_json(staging / f"{kind}.json", table)
        try:
            staging.rename(release)
        except OSError:
            if not release.is_dir():
                raise
            require(read_dataset(release) == (manifest, tables), "A different dataset already uses this version")

        if activate:
            marker = Path(temp) / "manifest.json"
            write_json(marker, manifest)
            marker.replace(destination / "manifest.json")
    return release


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Directory of a complete, versioned export")
    args = parser.parse_args()
    try:
        print(publish(args.source, ROOT / "frontend" / "public" / "data"))
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
