"""Open-plan, single-floor layouts measured in metres."""

from dataclasses import dataclass
from math import floor

Point = tuple[float, float]


@dataclass(frozen=True)
class Seat:
    id: str
    table: str
    area: str
    point: Point
    access: Point


def layout(number, config):
    canteen = f"sim-c{number}"
    floor_id = f"{canteen}-f1"
    window_count = config["windowsPerCanteen"]
    area_count = config["areasPerCanteen"]
    capacity = config["seatsPerCanteen"]
    width = max(6 + 3 * window_count, 4 + 10 * area_count)
    entrance, exit_point = (1, 10), (width - 1, 10)
    windows, areas, seats = [], [], []
    for i in range(window_count):
        x = 4 + 3 * i
        model = config["windowTypes"][i % len(config["windowTypes"])]
        windows.append({
            "id": f"{floor_id}-w{i + 1:02}", "type": model["id"],
            "position": (x, 2), "queueEntry": (x, 9),
            "queuePoints": [(round(x + 0.6 * (k % 3 - 1), 2), round(3 + 0.65 * (k // 3), 2))
                            for k in range(27)],
            "serviceSeconds": model["serviceSeconds"], "popularity": model["popularity"],
        })
    height = 16
    for i in range(area_count):
        area = f"{floor_id}-a{i + 1:02}"
        left = 2 + 10 * i
        area_capacity = capacity // area_count + (i < capacity % area_count)
        tables = []
        for n in range((area_capacity + 5) // 6):
            x, y = left + 2.5 + 4.5 * (n % 2), 15 + 3 * (n // 2)
            table = f"{area}-t{n + 1:02}"
            table_seats = []
            for k in range(min(6, area_capacity - 6 * n)):
                sy = y + (-0.65 if k < 3 else 0.65)
                sx = x + (k % 3 - 1) * 0.65
                access = (x - 1.45, sy)
                seat = Seat(f"{table}-s{k + 1}", table, area, (sx, sy), access)
                seats.append(seat)
                table_seats.append({"id": seat.id, "position": seat.point, "access": seat.access})
            tables.append({"id": table, "bounds": (x - 1, y - 0.35, x + 1, y + 0.35), "seats": table_seats})
            height = max(height, y + 2)
        area_height = tables[-1]["bounds"][3] + 1.5
        areas.append({"id": area, "bounds": (left, 12, left + 9.5, area_height), "tables": tables})
    row = {"canteenId": canteen, "floorId": floor_id, "bounds": (0, 0, width, height),
           "entrance": entrance, "exit": exit_point, "mainAisle": (0, 9.5, width, 10.5),
           "windows": windows, "areas": areas}
    return row, seats


def nearby(nodes, radius):
    """Yield each undirected pair once, including exact-radius pairs."""
    grid = {}
    limit = radius * radius
    for student, x, y in nodes:
        cx, cy = floor(x / radius), floor(y / radius)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for other, ox, oy in grid.get((cx + dx, cy + dy), ()):
                    if (x - ox) ** 2 + (y - oy) ** 2 <= limit + 1e-12:
                        yield tuple(sorted((student, other)))
        grid.setdefault((cx, cy), []).append((student, x, y))
