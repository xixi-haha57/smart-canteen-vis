"""Validate sampled headcounts and the optional anonymous dining event log."""

from collections import Counter, defaultdict
from itertools import groupby
from typing import NamedTuple


def validate_traffic(traffic, queues, canteens, schema_version, has_events, require):
    for (canteen, floor, index), current in traffic.items():
        previous = traffic.get((canteen, floor, index - 1))
        if previous is not None:
            expected = previous["presentCount"] + current["entries"] - current["exits"]
            require(current["presentCount"] == expected, "Traffic does not conserve presence")
        if index == 0 and schema_version != "1.0.0":
            require(current["entries"] == current["exits"] == 0, "Initial traffic must have zero entries and exits")
        if floor is None:
            floor_rows = [traffic.get((canteen, item["id"], index)) for item in canteens[canteen]["floors"]]
            if floor_rows and all(row is not None for row in floor_rows):
                require(current["presentCount"] == sum(row["presentCount"] for row in floor_rows),
                        "Canteen presence differs from the complete set of floor samples")

    queued = Counter()
    for (canteen, floor, index, _), queue in queues.items():
        queued[canteen, floor, index] += queue["queueCount"]
        queued[canteen, None, index] += queue["queueCount"]
    for key, count in queued.items():
        if key in traffic:
            require(count <= traffic[key]["presentCount"], "Queue counts exceed observed presence")
    if schema_version != "1.0.0" and not has_events:
        for (canteen, floor, index), count in queued.items():
            if floor is not None and count:
                require((canteen, floor, index) in traffic or (canteen, None, index) in traffic,
                        "Nonempty queue needs matching presence observations")


class Presence(NamedTuple):
    canteen: str
    floor: str
    state: str
    window: str | None
    area: str | None


# Each transition records the location and resources after the event. Exit is
# allowed from any active state so abandoned queues and interrupted visits fit.
TRANSITIONS = {
    "choose-window": ({"present", "window-selected"}, "window-selected"),
    "start-queue": ({"window-selected"}, "queuing"),
    "start-service": ({"window-selected", "queuing"}, "serving"),
    "cancel-queue": ({"queuing"}, "present"),
    "seek-seat": ({"serving"}, "searching"),
    "start-dining": ({"searching"}, "dining"),
    "end-dining": ({"dining"}, "finished"),
    "move-floor": ({"present", "searching", "finished"}, None),
}
WINDOW_STATES = {"window-selected", "queuing", "serving"}


def next_presence(event, prior, windows, capacities, require):
    kind = event["event"]
    index = event["timeIndex"]
    canteen, floor = event["canteenId"], event["floorId"]
    window, area = event["windowId"], event["areaId"]
    initial = event["initialState"]
    require((kind == "initial") == (index == 0) == (initial is not None), "Invalid initial dining event")
    if kind in {"initial", "enter"}:
        require(prior is None, "Student is already present")
        state = initial if kind == "initial" else "present"
    else:
        require(prior is not None and prior.canteen == canteen, "Dining event requires current canteen presence")
        if kind == "move-floor":
            require(prior.floor != floor, "Floor transfer must change floors")
        else:
            require(prior.floor == floor, "A change of floor requires a transfer event")
        if kind == "exit":
            require(window is None and area is None, "Exit must not specify a window or area")
            return None
        allowed, next_state = TRANSITIONS[kind]
        require(prior.state in allowed, "Invalid dining state transition")
        state = next_state or prior.state
        if kind in {"start-queue", "start-service"}:
            require(window == prior.window, "Queue or service window changed without selection")
    if state in WINDOW_STATES:
        require(window in windows[canteen, floor], "Dining event requires a window on its floor")
    else:
        require(window is None, "Dining state has no service window")
    if state == "dining":
        require((canteen, floor, area) in capacities, "Dining event requires a seating area on its floor")
    elif area is not None:
        require(state == "searching" and (canteen, floor, area) in capacities,
                "Dining event has an invalid seating area")
    return Presence(canteen, floor, state, window, area)


def validate_dining_events(events, students, floors, end, traffic, queues, occupancy, require):
    windows = {place: {window["id"] for window in floor["windows"]} for place, floor in floors.items()}
    capacities = {(*place, area["id"]): area["capacity"] for place, floor in floors.items() for area in floor["areas"]}
    by_index = {}
    for index, group in groupby(sorted(events, key=lambda row: (row["timeIndex"], row["order"])),
                                key=lambda row: row["timeIndex"]):
        require(index <= end, "Dining event outside the sampling grid")
        by_index[index] = list(group)
        require(len({row["order"] for row in by_index[index]}) == len(by_index[index]), "Duplicate dining event order")

    samples = defaultdict(list)
    for table in (traffic, queues, occupancy):
        for key, row in table.items():
            samples[row["timeIndex"]].append((key, row))

    active = {}
    for index in sorted(by_index.keys() | samples.keys()):
        entries, exits = Counter(), Counter()
        for row in by_index.get(index, ()):
            student = row["studentId"]
            place = row["canteenId"], row["floorId"]
            require(student in students, "Unknown student in dining event")
            require(place in floors, "Unknown canteen or floor in dining event")
            prior = active.get(student)
            current = next_presence(row, prior, windows, capacities, require)
            if current is None:
                del active[student]
                exits[place] += 1
                exits[place[0], None] += 1
            else:
                active[student] = current
                if row["event"] == "enter":
                    entries[place] += 1
                    entries[place[0], None] += 1
                elif row["event"] == "move-floor":
                    exits[prior.canteen, prior.floor] += 1
                    entries[place] += 1

        state_counts = defaultdict(Counter)
        queued, area_present, dining = Counter(), Counter(), Counter()
        for canteen, floor, state, window, area in active.values():
            state_counts[canteen, floor][state] += 1
            state_counts[canteen, None][state] += 1
            if state == "queuing":
                queued[canteen, floor, window] += 1
            if area is not None:
                area_present[canteen, floor, area] += 1
            if state == "dining":
                dining[canteen, floor, area] += 1
        require(all(count <= capacities[key] for key, count in dining.items()), "Dining events exceed seating capacity")

        for key, row in samples[index]:
            if "entries" in row:
                place = key[:2]
                require((row["entries"], row["exits"], row["presentCount"]) ==
                        (entries[place], exits[place], state_counts[place].total()),
                        "Traffic disagrees with dining events")
            elif "queueCount" in row:
                require(row["queueCount"] == queued[key[0], key[1], key[3]], "Queue disagrees with dining events")
            else:
                area = key[0], key[1], key[3]
                require((row["presentCount"], row["diningCount"], row["occupiedSeats"]) ==
                        (area_present[area], dining[area], dining[area]), "Seat occupancy disagrees with dining events")
