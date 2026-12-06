"""Configure, export and summarize a single reproducible scenario."""

from datetime import datetime, timedelta
from hashlib import sha256
import json
from statistics import mean, median
from time import perf_counter
from math import ceil, isfinite

from .engine import SCENARIOS, Simulation
from .survey import SCENARIO

GENERATOR_VERSION = "1.0.0"
KINDS = ("canteens", "students", "diningEvents", "traffic", "queues", "occupancy",
         "layouts", "spatialFrames", "contacts", "preview")


def check_config(config):
    for key in ("studentCount", "canteenCount", "windowsPerCanteen", "areasPerCanteen",
                "seatsPerCanteen", "durationSeconds", "intervalSeconds"):
        if type(config[key]) is not int or config[key] <= 0:
            raise ValueError(f"{key} must be a positive integer")
    if config["durationSeconds"] % config["intervalSeconds"]:
        raise ValueError("The horizon must align to the sampling interval")
    if config["seatsPerCanteen"] < config["areasPerCanteen"]:
        raise ValueError("Each dining area needs at least one seat")
    if type(config["seed"]) is not int or not 0 <= config["seed"] <= 2**53 - 1:
        raise ValueError("The seed must be a non-negative safe integer")
    if len(config["gradePeaksSeconds"]) != 4 or not config["windowTypes"]:
        raise ValueError("Four grade peaks and at least one window type are required")
    for pair in [config["diningSeconds"], config["walkingMetresPerSecond"],
                 *(w["serviceSeconds"] for w in config["windowTypes"])]:
        if len(pair) != 2 or not all(isfinite(x) for x in pair) or not 0 < pair[0] <= pair[1]:
            raise ValueError("Invalid duration or speed range")
    for section in ("release", "stagger"):
        if not 0 <= config[section]["share"] <= 1:
            raise ValueError(f"{section} share must be between 0 and 1")
    if not config["stagger"]["offsetsSeconds"] or not isfinite(config["contactMetres"]) or config["contactMetres"] <= 0:
        raise ValueError("A positive contact radius and stagger offsets are required")
    closure = config["closure"]
    if not 0 < closure["startSecond"] < closure["endSecond"] <= config["durationSeconds"]:
        raise ValueError("Window closure must fit the simulation horizon")
    if not 1 <= closure["canteen"] <= config["canteenCount"] or any(
        not 1 <= index <= config["windowsPerCanteen"] for index in closure["windows"]
    ) or len(set(closure["windows"])) != len(closure["windows"]):
        raise ValueError("Closure references invalid or repeated windows")


def summarize(sim, rows, elapsed):
    waits = sorted(delay for windows in sim.windows for w in windows.values() for delay in w.waits)
    total_series = total_by_time(rows["preview"])
    peak = max(total_series, key=total_series.get)
    return {
        "students": len(sim.students), "entered": sum(sim.total_entries.values()),
        "departed": sum(sim.total_exits.values()), "unfinished": len(sim.active),
        "peakPresent": total_series[peak], "peakIndex": peak,
        "waitSamples": len(waits), "waitMeanSeconds": mean(waits) if waits else None,
        "waitMedianSeconds": median(waits) if waits else None,
        "waitP90Seconds": waits[ceil(0.9 * len(waits)) - 1] if waits else None,
        "peakSeatRate": max(r["occupiedSeats"] / r["seatCapacity"] for r in rows["preview"]),
        "contacts": len(rows["contacts"]), "positions": sum(len(row["nodes"]) for row in rows["spatialFrames"]),
        "rerouted": sim.reroutes, "staggered": sum(s.stagger != 0 for s in sim.students),
        "seconds": round(elapsed, 3),
        "canteens": [{
            "id": plan["canteenId"],
            "queueMean": mean(samples), "queueMax": max(samples),
        } for plan in sim.layouts if (samples := [
            row["queueCount"] for row in rows["preview"] if row["canteenId"] == plan["canteenId"]
        ])],
    }


def total_by_time(rows):
    values = {}
    for row in rows:
        index = row["timeIndex"]
        values[index] = values.get(index, 0) + row["presentCount"]
    return values


def generate(config, scenario, version):
    check_config(config)
    start = datetime.fromisoformat(f'{config["date"]}T{config["start"]}+08:00')
    sample_count = config["durationSeconds"] // config["intervalSeconds"]
    clock = perf_counter()
    simulator = Simulation(config, scenario)
    rows = simulator.run()
    summary = summarize(simulator, rows, perf_counter() - clock)
    for plan in simulator.layouts:
        rows["layouts"].append(json.loads(json.dumps(plan)))
        areas = [{"id": area["id"], "label": f"就餐区 {i + 1}",
                  "capacity": sum(len(t["seats"]) for t in area["tables"])}
                 for i, area in enumerate(plan["areas"])]
        capacity = sum(area["capacity"] for area in areas)
        n = len(rows["canteens"]) + 1
        rows["canteens"].append({"id": plan["canteenId"], "label": f"模拟食堂 {n}", "capacity": capacity,
            "floors": [{"id": plan["floorId"], "label": "一层", "capacity": capacity, "areas": areas,
                "windows": [{"id": win["id"], "label": f"窗口 {i + 1}",
                    "serviceCapacityPerMinute": 120 / sum(win["serviceSeconds"])}
                    for i, win in enumerate(plan["windows"])]}]})
    for student in simulator.students:
        plan = simulator.layouts[student.canteen]
        rows["students"].append({
            "id": student.id, "grade": student.grade, "canteenId": plan["canteenId"],
            "arrivalSecond": student.arrival, "windowPreference": student.preference,
            "areaPreference": plan["areas"][student.area]["id"], "diningSeconds": student.dining,
            "walkingMetresPerSecond": round(student.speed, 6), "staggerSeconds": student.stagger,
            "finalStatus": student.state if student.state in {"departed", "not-arrived"} else "unfinished",
        })
    identity = {"schemaVersion": "1.2.0", "datasetId": scenario, "datasetVersion": version}
    parameters = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False)
    manifest = {
        **identity, "source": "survey-informed-synthetic" if scenario == SCENARIO else "synthetic",
        "label": SCENARIOS[scenario], "seed": config["seed"],
        "generationStatus": "generated", "timeZone": "Asia/Shanghai", "startTime": start.isoformat(),
        "endTime": (start + timedelta(seconds=config["durationSeconds"])).isoformat(),
        "sampleIntervalSeconds": config["intervalSeconds"],
        "periods": [{"id": "lunch", "label": "仿真午餐时段", "startIndex": 0, "endIndex": sample_count}],
        "availableTables": list(KINDS),
        "simulation": {"configVersion": config["configVersion"], "generatorVersion": GENERATOR_VERSION,
            "studentCount": len(simulator.students), "configHash": sha256(parameters.encode()).hexdigest(),
            "parameters": config, "algorithmStatus": "pending", "recommendationStatus": "pending"},
    }
    return manifest, {kind: {**identity, "kind": kind, "origin": "observations", "rows": rows[kind]}
                      for kind in KINDS}, summary
