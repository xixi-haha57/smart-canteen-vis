"""Paired simulation statistics, computed from the published observation contract."""

from collections import defaultdict
from math import ceil
from statistics import mean, median, stdev

from algorithm.contract import require
from algorithm.simulation.export import total_by_time


def waiting_times(events, duration):
    queue, searching, serving = {}, {}, {}
    completed, cancelled = defaultdict(int), defaultdict(int)
    last, seat, service, windows = {}, {}, {}, {}
    for event in events:
        student, second, kind = event["studentId"], event["atSecond"], event["event"]
        if kind == "start-queue":
            queue[student] = second
        elif kind == "cancel-queue":
            cancelled[student] += second - queue.pop(student)
        elif kind == "start-service":
            last[student] = second - queue.pop(student)
            completed[student] += last[student]
            serving[student] = second
            windows[student] = event["windowId"]
        elif kind == "seek-seat":
            service[student] = second - serving.pop(student)
            searching[student] = second
        elif kind == "start-dining":
            seat[student] = second - searching.pop(student)
    censored = sum(duration - start for start in queue.values())
    total = sum(completed.values()) + sum(cancelled.values()) + censored
    return last, seat, service, windows, total, censored, len(queue), len(searching), sum(cancelled.values())


def summarize(manifest, tables):
    config = manifest["simulation"]["parameters"]
    step, duration = config["intervalSeconds"], config["durationSeconds"]
    preview = tables["preview"]["rows"]
    events = tables["diningEvents"]["rows"]
    last, seat, service, windows, queue_total, censored_seconds, censored_queues, censored_seats, cancelled = waiting_times(
        events, duration)
    waits = sorted(last.values())
    return {
        "peakPresent": max(total_by_time(preview).values()),
        "queueMeanSeconds": mean(waits),
        "queueMedianSeconds": median(waits),
        "queueP90Seconds": waits[ceil(.9 * len(waits)) - 1],
        "queueTotalSeconds": queue_total,
        "seatSearchMeanSeconds": mean(seat.values()),
        "seatQueueStudentSeconds": step * sum(state == "waiting-seat" for row in tables["spatialFrames"]["rows"]
                                             if row["timeIndex"] * step < duration for _, _, _, state in row["nodes"]),
        "fullSeatSeconds": step * sum(row["occupiedSeats"] == row["seatCapacity"] for row in preview
                                     if row["timeIndex"] * step < duration),
        "maxSeatRate": max(row["occupiedSeats"] / row["seatCapacity"] for row in preview),
        "contacts": len(tables["contacts"]["rows"]),
        "queuedSamples": len(waits),
        "seatSamples": len(seat),
        "cancelledQueueSeconds": cancelled,
        "censoredQueueSeconds": censored_seconds,
        "censoredQueues": censored_queues,
        "censoredSeats": censored_seats,
    }, service, windows


METRICS = ("peakPresent", "queueMeanSeconds", "queueMedianSeconds", "queueP90Seconds", "queueTotalSeconds",
           "seatSearchMeanSeconds", "seatQueueStudentSeconds", "fullSeatSeconds", "maxSeatRate", "contacts")


def paired_summary(pairs):
    def stats(values):
        return {"mean": mean(values), "sd": stdev(values) if len(values) > 1 else None}
    return {key: {group: stats([pair[group][key] for pair in pairs])
                  for group in ("classRelease", "staggered", "difference")} for key in METRICS}


def compare(seed, first, second):
    baseline_manifest, baseline = first
    stagger_manifest, staggered = second
    identity = ("id", "grade", "canteenId", "windowPreference", "areaPreference", "diningSeconds", "walkingMetresPerSecond")
    def student_attributes(tables):
        return sorted(tuple(row[key] for key in identity) for row in tables["students"]["rows"])
    require(baseline_manifest["seed"] == stagger_manifest["seed"] == seed, "Pair seeds differ")
    require(baseline_manifest["simulation"]["configHash"] == stagger_manifest["simulation"]["configHash"] and
            baseline_manifest["simulation"]["parameters"] == stagger_manifest["simulation"]["parameters"],
            "Pair parameters differ")
    require(student_attributes(baseline) == student_attributes(staggered), "Paired student attributes differ")
    require(baseline["layouts"]["rows"] == staggered["layouts"]["rows"], "Paired layouts or service rules differ")
    a, durations_a, windows_a = summarize(baseline_manifest, baseline)
    b, durations_b, windows_b = summarize(stagger_manifest, staggered)
    common = durations_a.keys() & durations_b.keys()
    return {"seed": seed, "configHash": baseline_manifest["simulation"]["configHash"],
            "sourceVersion": baseline_manifest["datasetVersion"], "students": len(baseline["students"]["rows"]),
            "shiftedStudents": sum(row["staggerSeconds"] != 0 for row in staggered["students"]["rows"]),
            "commonCompletedService": len(common),
            "changedWindows": sum(windows_a[id] != windows_b[id] for id in common),
            "changedServiceSeconds": sum(durations_a[id] != durations_b[id] for id in common),
            "classRelease": a, "staggered": b, "difference": {key: b[key] - a[key] for key in METRICS}}
