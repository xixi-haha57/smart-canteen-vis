"""Run facility and student events to completion or the configured horizon."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from heapq import heappop, heappush
from itertools import count
from math import ceil, dist
from random import Random

from .space import layout, nearby
from .survey import SCENARIO

SCENARIOS = {
    "normal_lunch": "正常午餐",
    "class_release": "集中下课",
    "window_closure": "窗口临时关闭",
    "staggered_lunch": "错峰就餐",
}
BASE_SCENARIOS = tuple(SCENARIOS)
SCENARIOS[SCENARIO] = "问卷引导仿真"


@dataclass
class Student:
    id: str
    grade: str
    canteen: int
    arrival: int
    preference: str
    area: int
    dining: int
    speed: float
    sensitivity: float
    stagger: int
    rng: Random
    state: str = "not-arrived"
    window: str | None = None
    seat: object = None
    queue_since: int = 0
    point: tuple = (0, 0)
    motion: tuple | None = None
    budget: int | None = None
    wait_tolerance: int | None = None
    prefer_shorter_queue: bool = False

    def position(self, second):
        if self.motion is None:
            return self.point
        started, finished, points, length = self.motion
        remaining = length * min(1, (second - started) / (finished - started))
        for a, b in zip(points, points[1:]):
            segment = dist(a, b)
            if 0 < segment and remaining <= segment:
                ratio = remaining / segment
                return tuple(x + ratio * (y - x) for x, y in zip(a, b))
            remaining -= segment
        return points[-1]


@dataclass
class Window:
    model: dict
    queue: deque = field(default_factory=deque)
    opened: bool = True
    serving: Student | None = None
    waits: list = field(default_factory=list)
    completed: int = 0

    @property
    def mean_service(self):
        return sum(self.model["serviceSeconds"]) / 2

    def estimate(self):
        if not self.opened:
            return None
        # The realized service completion timestamp is deliberately unavailable here.
        return round(self.mean_service * (len(self.queue) + 0.5 * (self.serving is not None)))


def population(config, scenario):
    rng = Random(config["seed"])
    models = config["windowTypes"]
    release = config["release"]
    stagger = config["stagger"]
    if scenario == SCENARIO:
        profile = config["surveyProfile"]
        for number in range(1, config["studentCount"] + 1):
            grade = rng.choices(range(1, 4), weights=profile["gradeWeights"])[0]
            start, stop = rng.choices(profile["arrivalBins"], weights=profile["arrivalWeights"])[0]
            arrival = rng.randrange(start, stop)
            delta = rng.choice(profile["participationOffsets"]) if rng.random() < profile["participationShare"] else 0
            shifted = min(config["durationSeconds"], max(1, arrival + delta))
            preference = rng.choices(models, weights=profile["windowWeights"])[0]["id"]
            tolerance = rng.choices(profile["waitToleranceSeconds"], weights=profile["waitWeights"])[0]
            yield Student(f"s{number:04}", f"year{grade}", 0, shifted, preference,
                rng.randrange(config["areasPerCanteen"]), rng.randint(*config["diningSeconds"]),
                rng.uniform(*config["walkingMetresPerSecond"]), 600 / tolerance, shifted - arrival,
                Random(rng.getrandbits(64)), budget=rng.choices(profile["priceBudgets"], weights=profile["budgetWeights"])[0],
                wait_tolerance=tolerance, prefer_shorter_queue=rng.random() < profile["reselectShare"])
        return
    for number in range(1, config["studentCount"] + 1):
        grade = rng.randrange(4)
        ordinary = rng.gauss(config["gradePeaksSeconds"][grade], config["normalSpreadSeconds"])
        released = rng.random() < release["share"]
        cluster = rng.gauss(release["second"], release["spreadSeconds"])
        shift_applies = rng.random() < stagger["share"]
        shift = rng.choice(stagger["offsetsSeconds"])
        base = cluster if released and scenario in {"class_release", "staggered_lunch"} else ordinary
        delta = shift if released and shift_applies and scenario == "staggered_lunch" else 0
        arrival = min(config["durationSeconds"], max(1, round(base)))
        shifted = min(config["durationSeconds"], max(1, arrival + delta))
        yield Student(
            f"s{number:04}", f"year{grade + 1}", rng.randrange(config["canteenCount"]),
            shifted, rng.choice(models)["id"], rng.randrange(config["areasPerCanteen"]),
            rng.randint(*config["diningSeconds"]), rng.uniform(*config["walkingMetresPerSecond"]),
            rng.uniform(0.65, 1.35), shifted - arrival, Random(rng.getrandbits(64)),
        )


class Simulation:
    def __init__(self, config, scenario):
        self.config = config
        self.horizon = config["durationSeconds"]
        self.step = config["intervalSeconds"]
        self.radius = config["contactMetres"]
        self.survey_profile = config.get("surveyProfile") if scenario == SCENARIO else None
        self.students = list(population(config, scenario))
        self.layouts, seat_lists = zip(*(layout(i + 1, config) for i in range(config["canteenCount"])))
        self.free_seats = [{seat.id: seat for seat in seats} for seats in seat_lists]
        self.seat_lines = [deque() for _ in self.layouts]
        self.windows = [{w["id"]: Window(w) for w in plan["windows"]} for plan in self.layouts]
        self.active = {}
        self.heap = []
        self.sequence = count()
        self.rows = defaultdict(list)
        self.entries, self.exits = Counter(), Counter()
        self.total_entries, self.total_exits = Counter(), Counter()
        self.reroutes = 0
        for student in self.students:
            self.schedule(student.arrival, self.enter, student)
        if scenario == "window_closure":
            closure = config["closure"]
            group = self.windows[closure["canteen"] - 1]
            identifiers = list(group)
            for index in closure["windows"]:
                window = group[identifiers[index - 1]]
                self.schedule(closure["startSecond"], self.close, window)
                self.schedule(closure["endSecond"], self.reopen, window)

    def schedule(self, second, action, *args):
        heappush(self.heap, (second, next(self.sequence), action, args))

    def event(self, time, student, name, state, window=None, area=None, seat=None):
        plan = self.layouts[student.canteen]
        self.rows["diningEvents"].append({
            "canteenId": plan["canteenId"], "floorId": plan["floorId"], "studentId": student.id,
            "timeIndex": (time + self.step - 1) // self.step, "order": len(self.rows["diningEvents"]),
            "event": name, "initialState": None, "atSecond": time,
            "windowId": window, "areaId": area, "seatId": seat,
        })
        student.state = state
        student.window = window

    def walk(self, time, student, target, action, *args, approach=None, egress=None):
        start = student.point if egress is None else egress
        access = target if approach is None else approach
        points = (student.point, start, (start[0], 10), (access[0], 10), access, target)
        length = sum(dist(a, b) for a, b in zip(points, points[1:]))
        finish = time + max(1, ceil(length / student.speed))
        student.motion = (time, finish, points, length)
        self.schedule(finish, self.arrive, student, target, action, args)

    def arrive(self, time, student, target, action, args):
        student.point = target
        student.motion = None
        action(time, student, *args)

    def enter(self, time, student):
        student.point = self.layouts[student.canteen]["entrance"]
        self.active[student.id] = student
        self.entries[student.canteen] += 1
        self.total_entries[student.canteen] += 1
        self.event(time, student, "enter", "present")
        self.choose(time, student)

    def choose(self, time, student):
        options = [w for w in self.windows[student.canteen].values()
                   if w.opened and len(w.queue) < len(w.model["queuePoints"])]
        if not options:
            self.schedule(time + 5, self.choose, student)
            return
        window = min(options, key=lambda w: self.window_score(student, w))
        self.event(time, student, "choose-window", "window-selected", window.model["id"])
        self.walk(time, student, window.model["queueEntry"], self.enqueue, window)

    def enqueue(self, time, student, window):
        if not window.opened or len(window.queue) == len(window.model["queuePoints"]):
            self.choose(time, student)
            return
        if self.survey_profile and student.prefer_shorter_queue and window.estimate() + window.mean_service > student.wait_tolerance:
            alternatives = [w for w in self.windows[student.canteen].values() if w is not window and w.opened
                            and len(w.queue) < len(w.model["queuePoints"])
                            and w.estimate() + w.mean_service + 30 < window.estimate() + window.mean_service]
            if alternatives:
                alternate = min(alternatives, key=lambda w: self.window_score(student, w))
                self.reroutes += 1
                self.event(time, student, "choose-window", "window-selected", alternate.model["id"])
                # Check capacity at arrival, but do not oscillate due to this behavior.
                self.walk(time, student, alternate.model["queueEntry"], self.join_queue, alternate)
                return
        self.join_queue(time, student, window)

    def window_score(self, student, window):
        price_penalty = 0
        if self.survey_profile:
            price = self.survey_profile["assumedWindowPrices"][window.model["type"]]
            price_penalty = max(0, price - student.budget) * 8
        return (student.sensitivity * window.estimate() + window.mean_service
                + dist(student.point, window.model["queueEntry"]) / student.speed
                - 24 * (window.model["type"] == student.preference) - 12 * window.model["popularity"] + price_penalty)

    def join_queue(self, time, student, window):
        if not window.opened or len(window.queue) == len(window.model["queuePoints"]):
            self.choose(time, student)
            return
        window.queue.append(student)
        student.queue_since = time
        self.event(time, student, "start-queue", "queuing", window.model["id"])
        self.serve(time, window)

    def serve(self, time, window):
        if not window.opened or window.serving is not None or not window.queue:
            return
        student = window.queue.popleft()
        window.serving = student
        window.waits.append(time - student.queue_since)
        student.point = window.model["position"]
        self.event(time, student, "start-service", "serving", window.model["id"])
        self.schedule(time + student.rng.randint(*window.model["serviceSeconds"]), self.finish_service, window)

    def finish_service(self, time, window):
        student = window.serving
        window.serving = None
        window.completed += 1
        self.event(time, student, "seek-seat", "searching")
        self.walk(time, student, (student.point[0], 11), self.join_seat_line)
        self.serve(time, window)

    def close(self, time, window):
        window.opened = False
        for rank, student in enumerate(window.queue):
            student.point = window.model["queuePoints"][rank]
            self.event(time, student, "cancel-queue", "present")
            self.reroutes += 1
            self.choose(time, student)
        window.queue.clear()

    def reopen(self, time, window):
        window.opened = True
        self.serve(time, window)

    def join_seat_line(self, time, student):
        self.seat_lines[student.canteen].append(student)
        self.allocate(time, student.canteen)

    def allocate(self, time, canteen):
        free, line = self.free_seats[canteen], self.seat_lines[canteen]
        while free and line:
            student = line.popleft()
            preferred = self.layouts[canteen]["areas"][student.area]["id"]
            seat = min(free.values(), key=lambda s: (s.area != preferred, dist(student.point, s.point), s.id))
            del free[seat.id]
            student.seat = seat
            self.walk(time, student, seat.point, self.start_dining, approach=seat.access)

    def start_dining(self, time, student):
        self.event(time, student, "start-dining", "dining", area=student.seat.area, seat=student.seat.id)
        self.schedule(time + student.dining, self.finish_dining, student)

    def finish_dining(self, time, student):
        seat = student.seat
        self.free_seats[student.canteen][seat.id] = seat
        self.event(time, student, "end-dining", "finished", seat=seat.id)
        student.seat = None
        # Leave the seat row by its access aisle before joining the central corridor.
        self.walk(time, student, self.layouts[student.canteen]["exit"], self.exit, egress=seat.access)
        self.allocate(time, student.canteen)

    def exit(self, time, student):
        del self.active[student.id]
        self.exits[student.canteen] += 1
        self.total_exits[student.canteen] += 1
        self.event(time, student, "exit", "departed")

    def sample(self, time, index):
        groups = defaultdict(list)
        for student in self.active.values():
            groups[student.canteen].append(student)
        for canteen, plan in enumerate(self.layouts):
            group = groups[canteen]
            windows = self.windows[canteen]
            place = {"canteenId": plan["canteenId"], "floorId": plan["floorId"], "timeIndex": index}
            queue_points = {}
            for identifier, window in windows.items():
                queue_points.update({s.id: window.model["queuePoints"][rank] for rank, s in enumerate(window.queue)})
                self.rows["queues"].append({
                    **place, "windowId": identifier, "queueCount": len(window.queue),
                    "serviceCapacityPerMinute": 60 / window.mean_service if window.opened else 0,
                    "estimatedWaitSeconds": window.estimate(), "open": window.opened,
                    "servingCount": int(window.serving is not None), "serviceCompleted": window.completed,
                    "waitSamples": len(window.waits), "actualWaitTotalSeconds": sum(window.waits),
                })
            nodes = []
            seat_line = {s.id for s in self.seat_lines[canteen]}
            for student in group:
                xy = queue_points.get(student.id)
                if xy is None:
                    xy = student.position(time)
                nodes.append([student.id, round(xy[0], 4), round(xy[1], 4),
                              "waiting-seat" if student.id in seat_line else student.state])
            pairs = sorted(nearby((node[:3] for node in nodes), self.radius))
            self.rows["spatialFrames"].append({**place, "nodes": nodes})
            self.rows["contacts"].extend({**place, "sourceId": a, "targetId": b} for a, b in pairs)
            grades = Counter(student.grade for student in group)
            dining = Counter(student.seat.area for student in group if student.state == "dining")
            capacity = 0
            for area in plan["areas"]:
                seats = sum(len(table["seats"]) for table in area["tables"])
                occupied = dining[area["id"]]
                capacity += seats
                self.rows["occupancy"].append({
                    **place, "areaId": area["id"], "presentCount": occupied, "diningCount": occupied,
                    "occupiedSeats": occupied, "seatOccupancyRate": occupied / seats,
                })
            flow = {"entries": self.entries[canteen], "exits": self.exits[canteen], "presentCount": len(group)}
            self.rows["traffic"].extend([{**place, **flow}, {**place, **flow, "floorId": None}])
            self.rows["preview"].append({
                **place, **flow, "cumulativeEntries": self.total_entries[canteen],
                "cumulativeExits": self.total_exits[canteen],
                "grades": [grades[f"year{i}"] for i in range(1, 5)],
                "queueCount": len(queue_points), "diningCount": dining.total(),
                "seatCapacity": capacity, "occupiedSeats": dining.total(),
                "contactNodes": len({student for pair in pairs for student in pair}), "contactEdges": len(pairs),
            })
        self.entries.clear()
        self.exits.clear()

    def run(self):
        for index, time in enumerate(range(0, self.horizon + 1, self.step)):
            while self.heap and self.heap[0][0] <= time:
                timestamp, _, action, args = heappop(self.heap)
                action(timestamp, *args)
            self.sample(time, index)
        return self.rows
