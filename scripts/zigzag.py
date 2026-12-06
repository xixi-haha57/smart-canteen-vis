"""Generate, check and publish exact H0 zigzag companion results."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from algorithm.contract import ROOT, read_json, validate_document
from algorithm.zigzag.analysis import analyze
from algorithm.zigzag.network import Network
from algorithm.zigzag.release import check, emit, metadata, publish


PUBLIC = ROOT / "frontend" / "public" / "data"
OUTPUT = ROOT / "data" / "results" / "stage03"


def peak_rss_bytes():
    if sys.platform != "win32":
        import resource

        scale = 1 if sys.platform == "darwin" else 1024
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * scale
    from ctypes import Structure, byref, c_size_t, c_ulong, c_void_p, sizeof, windll

    class Counters(Structure):
        _fields_ = [("size", c_ulong), ("faults", c_ulong), ("peak", c_size_t),
                    ("working", c_size_t), ("paged_peak", c_size_t), ("paged", c_size_t),
                    ("nonpaged_peak", c_size_t), ("nonpaged", c_size_t),
                    ("pagefile", c_size_t), ("pagefile_peak", c_size_t)]

    record = Counters()
    record.size = sizeof(record)
    current_process = windll.kernel32.GetCurrentProcess
    current_process.restype = c_void_p
    ok = windll.psapi.GetProcessMemoryInfo(c_void_p(current_process()), byref(record), record.size)
    return record.peak if ok else None


def parse_indices(value):
    if ":" in value:
        start, stop, step = map(int, value.split(":"))
        if step <= 0 or start > stop:
            raise ValueError("Invalid candidate range")
        return list(range(start, stop + 1, step))
    return [int(part) for part in value.split(",")] if value else []


def load_network(root, scene):
    catalog = read_json(root / "scenarios.json")
    validate_document("scenarioCatalog", catalog)
    matches = [r for r in catalog["scenarios"] if r["datasetId"] == scene]
    if len(matches) != 1:
        raise ValueError(f"Scenario is not published: {scene}")
    entry = matches[0]
    network = Network(root / scene / entry["datasetVersion"])
    if any(network.manifest[field] != entry[field] for field in ("datasetId", "datasetVersion")):
        raise ValueError("Scenario manifest does not match the published catalog")
    return network


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["generate", "validate", "publish"])
    parser.add_argument("--scenario", default="class_release")
    parser.add_argument("--canteen", default="sim-c1", help="Canteen ID, or all")
    parser.add_argument("--mode", choices=["paper", "presence"], default="presence")
    parser.add_argument("--grades", default="")
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int)
    parser.add_argument("--resolutions", default="2:90:2")
    parser.add_argument("--snapshots", help="Comma-separated actual sample indexes")
    parser.add_argument("--max-recommendations", type=int, default=5)
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--membership-time-limit", type=int, default=8,
                        help="Seconds per exact membership solver call during generation")
    parser.add_argument("--public", type=Path, default=PUBLIC)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--bundle", type=Path, help="Existing result directory for validation or publication")
    args = parser.parse_args()
    if args.membership_time_limit < 1:
        parser.error("--membership-time-limit must be positive")
    try:
        source = (args.scenario if args.bundle is None else read_json(args.bundle / "analysis.json")["datasetId"])
        network = load_network(args.public, source)
        end = network.end if args.end is None else args.end
        snapshots = sorted(set(parse_indices(args.snapshots))) if args.snapshots is not None else sorted({args.start, (args.start + end) // 2, end})
        settings = {"canteenId": None if args.canteen == "all" else args.canteen,
                    "grades": sorted(set(filter(None, args.grades.split(",")))), "nodeMode": args.mode,
                    "startIndex": args.start, "endIndex": end, "candidates": parse_indices(args.resolutions),
                    "maxRecommendations": args.max_recommendations, "snapshotIndices": snapshots}
        if args.bundle is not None and args.action == "generate":
            raise ValueError("--bundle is for validating or publishing an existing calculation")
        analysis = metadata(network, settings, args.version) if args.bundle is None else None
        bundle = args.bundle if args.bundle is not None else args.output / analysis["analysisId"] / args.version
        clock = perf_counter()
        if args.action == "generate":
            if bundle.exists():
                check(bundle, network)
                print(f"Verified cached bundle {bundle}", flush=True)
            else:
                bundle.parent.mkdir(parents=True, exist_ok=True)
                with TemporaryDirectory(dir=bundle.parent) as temp:
                    stage = Path(temp) / "bundle"
                    stage.mkdir()
                    results = analyze(network, settings, lambda r, n, seconds:
                                      print(f"r={r}: {n} bars, {seconds:.3f}s", flush=True),
                                      membership_time_limit=args.membership_time_limit)
                    emit(stage, analysis, results)
                    check(stage, network)
                    stage.rename(bundle)
                print(f"Generated {bundle}", flush=True)
        elif args.action == "validate":
            check(bundle, network)
            print(f"Validated {bundle}", flush=True)
        else:
            print(f"Published {publish(bundle, args.public / 'zigzag', network)}", flush=True)
        print(f"{perf_counter() - clock:.3f}s", flush=True)
        print(f"peak_rss_bytes={peak_rss_bytes()}", flush=True)
    except (ValueError, OSError, KeyError, ArithmeticError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
