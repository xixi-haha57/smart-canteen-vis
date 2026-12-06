"""Generate, validate and publish synthetic lunch scenarios."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from algorithm.contract import ROOT, read_dataset, read_json, validate_document
from algorithm.simulation.engine import BASE_SCENARIOS, SCENARIOS
from algorithm.simulation.survey import SCENARIO, configure
from algorithm.simulation.export import generate
from scripts.publish_data import publish, write_json

DEFAULT_OUTPUT = ROOT / "data" / "processed" / "stage02"
DEFAULT_DESTINATION = ROOT / "frontend" / "public" / "data"
DEFAULT_CONFIG = ROOT / "algorithm" / "simulation" / "config.json"


def publish_scenarios(sources, destination):
    catalog_path = destination / "scenarios.json"
    current = {}
    if catalog_path.exists():
        catalog = read_json(catalog_path)
        validate_document("scenarioCatalog", catalog)
        current = {row["datasetId"]: row for row in catalog["scenarios"]}
    first = None
    for source in sources:
        release = publish(source, destination, activate=False)
        manifest = read_json(release / "manifest.json")
        entry = {field: manifest[field] for field in ("datasetId", "datasetVersion", "label")}
        current[entry["datasetId"]] = entry
        if first is None or manifest["datasetId"] == "normal_lunch":
            first = manifest
        print(f"Published {release}")
    if "normal_lunch" in current and first["datasetId"] != "normal_lunch":
        entry = current["normal_lunch"]
        first = read_json(destination / entry["datasetId"] / entry["datasetVersion"] / "manifest.json")
    ordered = [current[name] for name in SCENARIOS if name in current]
    with TemporaryDirectory(dir=destination) as temp:
        for name, contents in (("manifest.json", first), ("scenarios.json", {"scenarios": ordered})):
            marker = Path(temp) / name
            write_json(marker, contents)
            marker.replace(destination / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["generate", "validate", "publish"])
    parser.add_argument("--scenario", choices=[*SCENARIOS, "all"], default="all")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--students", type=int)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--destination", type=Path, default=DEFAULT_DESTINATION)
    parser.add_argument("--version", default="1.0.1")
    parser.add_argument("--survey", type=Path, default=DEFAULT_DESTINATION / "survey" / "campus_dining_survey_summary.json")
    parser.add_argument("--survey-pressure", action="store_true", help="Increase assumed service durations in the survey scenario")
    args = parser.parse_args()
    sources = [args.output / name for name in BASE_SCENARIOS] if args.scenario == "all" else [args.output / args.scenario]
    try:
        if args.action == "generate":
            config = read_json(args.config)
            if args.scenario == SCENARIO:
                config = configure(config, args.survey, pressure=args.survey_pressure)
            if args.seed is not None:
                config["seed"] = args.seed
            if args.students is not None:
                config["studentCount"] = args.students
            summaries = {}
            for source in sources:
                manifest, tables, summary = generate(config, source.name, args.version)
                validate_document("manifest", manifest)
                source.mkdir(parents=True, exist_ok=True)
                write_json(source / "manifest.json", manifest)
                for kind, table in tables.items():
                    write_json(source / f"{kind}.json", table)
                summary["bytes"] = {name: (source / name).stat().st_size
                                    for name in ["manifest.json", *(f"{k}.json" for k in tables)]}
                summaries[source.name] = summary
                print(f"Generated {source}: {summary['students']} students, {summary['contacts']} contacts", flush=True)
                del tables
            write_json(args.output / "summary.json", summaries)
        elif args.action == "validate":
            for source in sources:
                read_dataset(source)
                print(f"Validated {source}", flush=True)
        else:
            publish_scenarios(sources, args.destination)
    except (KeyError, ValueError, OSError, TypeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
