"""Build immutable experiment summaries and precompute representative Stage 5 scopes."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from jsonschema import Draft7Validator

from algorithm.contract import ROOT, read_json, require
from algorithm.experiments.stagger import compare, paired_summary, summarize
from algorithm.experiments.scopes import network_experiments
from algorithm.simulation.export import generate
from algorithm.zigzag.network import Network
from algorithm.zigzag.release import publish
from scripts.publish_data import write_json
from scripts.zigzag import PUBLIC

VERSION = "1.0.0"
RESULTS = ROOT / "data" / "results" / "stage05"


def paired(public):
    catalog = read_json(public / "scenarios.json")["scenarios"]
    def source(name):
        entry = next(row for row in catalog if row["datasetId"] == name)
        path = public / name / entry["datasetVersion"]
        manifest = read_json(path / "manifest.json")
        kinds = ("diningEvents", "students", "preview", "spatialFrames", "contacts", "layouts")
        return manifest, {kind: read_json(path / f"{kind}.json") for kind in kinds}
    first, second = source("class_release"), source("staggered_lunch")
    require(first[0]["seed"] == second[0]["seed"] == 42, "Published reference pair must use seed 42")
    config = first[0]["simulation"]["parameters"]
    pairs = [compare(42, first, second)]
    print("seed 42 verified from the active release", flush=True)
    for seed in range(43, 47):
        pair = [generate({**config, "seed": seed}, scene, VERSION)[:2] for scene in ("class_release", "staggered_lunch")]
        pairs.append(compare(seed, *pair))
        print(f"seed {seed} generated and paired", flush=True)
    references = []
    for name in ("normal_lunch", "window_closure"):
        manifest, tables = source(name)
        metrics, *_ = summarize(manifest, tables)
        references.append({"datasetId": name, "datasetVersion": manifest["datasetVersion"],
                           "seed": manifest["seed"], "metrics": metrics})
    return {"kind": "stagger", "version": VERSION, "source": "synthetic", "generatorVersion": first[0]["simulation"]["generatorVersion"],
            "sampleIntervalSeconds": config["intervalSeconds"], "configVersion": config["configVersion"],
            "config": config, "pairs": pairs, "summary": paired_summary(pairs), "references": references}


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(read_json(path) == data, f"Experiment version already exists with different contents: {path}")
        return
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / path.name
        write_json(staged, data)
        staged.rename(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=("stagger", "networks", "publish"))
    parser.add_argument("--public", type=Path, default=PUBLIC)
    parser.add_argument("--output", type=Path, default=RESULTS)
    args = parser.parse_args()
    started = perf_counter()
    target = args.output / VERSION
    if args.part == "publish":
        schema = read_json(ROOT / "data" / "experiments.schema.json")
        payloads = {}
        for kind in ("stagger", "networks"):
            payload = read_json(target / f"{kind}.json")
            Draft7Validator({**schema, "$ref": f"#/definitions/{kind}"}).validate(payload)
            payloads[kind] = payload
        scopes = payloads["networks"]
        network = Network(args.public / scopes["datasetId"] / scopes["datasetVersion"])
        require(network.fingerprint == scopes["inputHash"], "Scope publication input hash differs")
        for scope in (*scopes["grades"], *scopes["periods"]):
            if scope["label"] != "global":
                source = args.output / "bundles" / scope["analysisId"] / scope["resultVersion"]
                publish(source, args.public / "experiments" / VERSION / "zigzag", network)
        for kind, payload in payloads.items():
            save(args.public / "experiments" / VERSION / f"{kind}.json", payload)
    else:
        filename = target / f"{args.part}.json"
        if filename.exists():
            print(f"Reusing {filename}", flush=True)
            return
        data = paired(args.public) if args.part == "stagger" else network_experiments(args.public, args.output, VERSION)
        save(filename, data)
    print(f"{args.part}: {perf_counter() - started:.2f}s", flush=True)


if __name__ == "__main__":
    main()
