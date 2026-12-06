"""Cross-check published simulation geometry, events and presentation summaries."""

from collections import Counter, defaultdict, deque
from hashlib import sha256
import json
from math import isclose

from .space import nearby


def verify_simulation(manifest, tables, end, require):
    from .export import KINDS, check_config

    def rows(kind):
        return tables[kind]["rows"]

    def index(items, key):
        result = {key(row): row for row in items}
        require(len(result) == len(items), "Duplicate simulation row")
        return result

    def sample(row):
        return row["canteenId"], row["floorId"], row["timeIndex"]

    metadata = manifest["simulation"]
    config = metadata["parameters"]
    check_config(config)
    encoded = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    require(sha256(encoded).hexdigest() == metadata["configHash"], "Simulation configuration hash mismatch")
    step = manifest["sampleIntervalSeconds"]
    require(step == config["intervalSeconds"] and step * end == config["durationSeconds"]
            and manifest["seed"] == config["seed"] and metadata["configVersion"] == config["configVersion"],
            "Simulation metadata disagrees with the sampling grid or seed")
    require(set(KINDS) <= tables.keys(), "Simulation export is incomplete")
    students = index(rows("students"), lambda row: row["id"])
    require(len(students) == metadata["studentCount"] == config["studentCount"], "Simulation student count mismatch")
    layouts = index(rows("layouts"), lambda row: (row["canteenId"], row["floorId"]))
    facilities = {(row["id"], floor["id"]): floor for row in rows("canteens") for floor in row["floors"]}
    require(layouts.keys() == facilities.keys() and len(layouts) == config["canteenCount"], "Simulation layout mismatch")
    seat_locations, known_windows = {}, {}
    for location, layout in layouts.items():
        floor = facilities[location]
        require({w["id"] for w in layout["windows"]} == {w["id"] for w in floor["windows"]}
                and {a["id"] for a in layout["areas"]} == {a["id"] for a in floor["areas"]},
                "Simulation layout disagrees with its facilities")
        known_windows[location] = {w["id"]: w for w in layout["windows"]}
        area_capacity = {a["id"]: a["capacity"] for a in floor["areas"]}
        for area in layout["areas"]:
            seats = [seat for table in area["tables"] for seat in table["seats"]]
            require(len(seats) == area_capacity[area["id"]], "Simulation seat count mismatch")
            for seat in seats:
                require(seat["id"] not in seat_locations, "Duplicate simulation seat")
                seat_locations[seat["id"]] = (*location, area["id"], seat["position"])

    frames = index(rows("spatialFrames"), sample)
    previews = index(rows("preview"), sample)
    traffic = index(rows("traffic"), sample)
    queue_samples = index(rows("queues"), lambda row: (*sample(row), row["windowId"]))
    occupancy = index(rows("occupancy"), lambda row: (*sample(row), row["areaId"]))
    contacts = defaultdict(set)
    for row in rows("contacts"):
        contacts[sample(row)].add(tuple(sorted((row["sourceId"], row["targetId"]))))
    expected_frames = {
        (*location, i) for location in layouts for i in range(end + 1)
    }
    require(
        frames.keys() == previews.keys() == expected_frames
        and traffic.keys() == expected_frames | {(canteen, None, i) for canteen, _, i in expected_frames}
        and queue_samples.keys() == {
            (canteen, floor, i, window)
            for canteen, floor, i in expected_frames
            for window in known_windows[canteen, floor]
        }
        and occupancy.keys() == {
            (canteen, floor, i, area["id"])
            for canteen, floor, i in expected_frames
            for area in facilities[canteen, floor]["areas"]
        },
        "Incomplete simulation time series",
    )
    require(contacts.keys() <= frames.keys(), "Contact has no spatial frame")

    events = defaultdict(list)
    previous = (-1, -1)
    for row in rows("diningEvents"):
        second = row.get("atSecond", -1)
        require((second, row["order"]) > previous and 0 < second <= step * end
                and (second + step - 1) // step == row["timeIndex"], "Simulation event clock mismatch")
        previous = second, row["order"]
        events[row["timeIndex"]].append(row)

    active, occupied, ever_entered, departed = {}, {}, set(), set()
    queues, serving = defaultdict(deque), {}
    entered, exited, wait_sum, wait_count, completions = (Counter() for _ in range(5))
    closure = config["closure"]
    closure_ids = set()
    if manifest["datasetId"] == "window_closure":
        number = closure["canteen"]
        closure_ids = {f"sim-c{number}-f1-w{i:02}" for i in closure["windows"]}

    def opened(window, second):
        return not (window in closure_ids and closure["startSecond"] <= second < closure["endSecond"])

    for idx in range(end + 1):
        for event in events[idx]:
            student, kind = event["studentId"], event["event"]
            location = event["canteenId"], event["floorId"]
            window, second, seat = event["windowId"], event["atSecond"], event.get("seatId")
            prior = active.get(student)
            if kind == "enter":
                require(student not in ever_entered and students[student]["arrivalSecond"] == second
                        and students[student]["canteenId"] == location[0], "Invalid simulated arrival")
                entered[location] += 1
                ever_entered.add(student)
            if kind == "start-queue":
                require(opened(window, second), "Queue joined while window closed")
                queues[window].append((student, second))
            if kind == "cancel-queue":
                prior_window = prior["windowId"]
                require(not opened(prior_window, second) and queues[prior_window][0][0] == student,
                        "Invalid closed window queue cancellation")
                queues[prior_window].popleft()
            if kind == "start-service":
                require(opened(window, second) and window not in serving and queues[window]
                        and queues[window][0][0] == student, "Service must follow the open window FIFO queue")
                _, since = queues[window].popleft()
                serving[window] = second
                wait_count[window] += 1
                wait_sum[window] += second - since
            if kind == "seek-seat":
                prior_window = prior["windowId"]
                minimum, maximum = known_windows[location][prior_window]["serviceSeconds"]
                require(prior_window in serving and minimum <= second - serving[prior_window] <= maximum,
                        "Window service duration mismatch")
                del serving[prior_window]
                completions[prior_window] += 1
            if kind == "start-dining":
                require(seat not in occupied and seat in seat_locations
                        and tuple(seat_locations[seat][:3]) == (*location, event["areaId"]),
                        "Invalid or double-booked simulation seat")
                occupied[seat] = student
            if kind == "end-dining":
                require(prior["seatId"] == seat and occupied.get(seat) == student
                        and second - prior["atSecond"] == students[student]["diningSeconds"],
                        "Simulation did not release a matching seat")
                del occupied[seat]
            if kind == "exit":
                del active[student]
                exited[location] += 1
                departed.add(student)
            else:
                active[student] = event

        groups = defaultdict(dict)
        for student, event in active.items():
            groups[event["canteenId"], event["floorId"]][student] = event
        for location, layout in layouts.items():
            key = *location, idx
            group = groups[location]
            nodes = frames[key]["nodes"]
            require(len(nodes) == len({node[0] for node in nodes}) and {node[0] for node in nodes} == group.keys(),
                    "Spatial nodes disagree with active students")
            x0, y0, x1, y1 = layout["bounds"]
            for student, x, y, state in nodes:
                event = group[student]
                kind = event["event"]
                allowed = {
                    "enter": {"present"}, "cancel-queue": {"present"}, "choose-window": {"window-selected"},
                    "start-queue": {"queuing"}, "start-service": {"serving"},
                    "seek-seat": {"searching", "waiting-seat"}, "start-dining": {"dining"},
                    "end-dining": {"finished"},
                }
                require(x0 <= x <= x1 and y0 <= y <= y1 and state in allowed[kind], "Invalid spatial position or state")
                if state == "dining":
                    require([x, y] == seat_locations[event["seatId"]][3], "Dining position is not the assigned seat")
            pairs = set(nearby((node[:3] for node in nodes), config["contactMetres"]))
            require(pairs == contacts.get(key, set()), "Contacts disagree with spatial distance")
            preview, flow = previews[key], traffic[key]
            require(all(preview[field] == flow[field] for field in ("presentCount", "entries", "exits")),
                    "Preview disagrees with traffic")
            require((preview["contactEdges"], preview["contactNodes"]) == (len(pairs), len({n for p in pairs for n in p}))
                    and preview["grades"] == [sum(students[s]["grade"] == f"year{i}" for s in group) for i in range(1, 5)],
                    "Preview disagrees with contact counts or grades")
            dining = sum(node[3] == "dining" for node in nodes)
            require(preview["queueCount"] == sum(node[3] == "queuing" for node in nodes)
                    and preview["diningCount"] == preview["occupiedSeats"] == dining
                    and preview["seatCapacity"] == facilities[location]["capacity"]
                    and preview["cumulativeEntries"] == entered[location]
                    and preview["cumulativeExits"] == exited[location],
                    "Preview disagrees with sampled dining counts")
            for window, model in known_windows[location].items():
                actual = queue_samples[*key, window]
                is_open = opened(window, idx * step)
                mean_service = sum(model["serviceSeconds"]) / 2
                expected = round(mean_service *
                                 (len(queues[window]) + 0.5 * (window in serving))) if is_open else None
                capacity = 60 / mean_service if is_open else 0
                require((actual["queueCount"], actual["open"], actual["servingCount"], actual["serviceCompleted"],
                         actual["waitSamples"], actual["actualWaitTotalSeconds"], actual["estimatedWaitSeconds"])
                        == (len(queues[window]), is_open, int(window in serving), completions[window],
                            wait_count[window], wait_sum[window], expected)
                        and isclose(actual["serviceCapacityPerMinute"], capacity, rel_tol=0, abs_tol=1e-9),
                        "Window series disagrees with event history")
    for student, row in students.items():
        status = "unfinished" if student in active else "departed" if student in departed else "not-arrived"
        require(row["finalStatus"] == status, "Student final status mismatch")
