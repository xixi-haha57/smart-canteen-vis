"""Read aligned contact and presence inputs from a published simulation."""

from collections import defaultdict
from hashlib import sha256
import json

from algorithm.contract import last_index, validate_document

from .graphs import Graph


class Network:
    def __init__(self, source):
        digest = sha256()

        def read(name):
            raw = (source / (name + ".json")).read_bytes()
            digest.update(name.encode() + b"\0" + sha256(raw).digest())
            return json.loads(raw)

        self.manifest = read("manifest")
        validate_document("manifest", self.manifest)
        if self.manifest["source"] not in {"synthetic", "survey-informed-synthetic"}:
            raise ValueError("Only published synthetic campus data is supported")
        self.end = last_index(self.manifest)
        available = set(self.manifest["availableTables"])
        kinds = ("students", "canteens", "spatialFrames", "contacts")
        if not available.issuperset(kinds):
            raise ValueError("Source is missing required network inputs")
        data = {}
        for name in kinds:
            table = read(name)
            if table["kind"] != name or table["origin"] != "observations" or any(
                table[k] != self.manifest[k] for k in ("schemaVersion", "datasetId", "datasetVersion")
            ):
                raise ValueError(f"{name} has a different source identity")
            data[name] = table["rows"]
        self.fingerprint = digest.hexdigest()
        students = sorted((row["id"], row["grade"]) for row in data["students"])
        self.ids = [item[0] for item in students]
        self.grades = [item[1] for item in students]
        ids = {value: i for i, value in enumerate(self.ids)}
        self.locations = {(c["id"], f["id"]) for c in data["canteens"] for f in c["floors"]}
        if len(ids) != len(self.ids):
            raise ValueError("Duplicate student ID")
        self.nodes = {}
        for row in data["spatialFrames"]:
            key = row["canteenId"], row["floorId"], row["timeIndex"]
            if key in self.nodes:
                raise ValueError("Duplicate spatial frame")
            nodes = {ids[node[0]] for node in row["nodes"]}
            if len(nodes) != len(row["nodes"]):
                raise ValueError("Duplicate spatial node")
            self.nodes[key] = nodes
        if self.nodes.keys() != {(*place, i) for place in self.locations for i in range(self.end + 1)}:
            raise ValueError("Missing or invalid spatial frame")
        self.edges = defaultdict(set)
        for row in data["contacts"]:
            key = row["canteenId"], row["floorId"], row["timeIndex"]
            a, b = sorted((ids[row["sourceId"]], ids[row["targetId"]]))
            if a == b or key not in self.nodes or not {a, b} <= self.nodes[key]:
                raise ValueError("Contact endpoints are not present at the contact location")
            self.edges[key].add((a, b))

    def frames(self, canteen, grades, mode, start, end):
        if mode not in {"paper", "presence"} or not 0 <= start <= end <= self.end:
            raise ValueError("Invalid scope or node mode")
        if not set(grades) <= {"year1", "year2", "year3", "year4"}:
            raise ValueError("Invalid grades")
        places = sorted(p for p in self.locations if canteen is None or p[0] == canteen)
        if not places:
            raise ValueError("Unknown canteen")
        selected = {i for i, grade in enumerate(self.grades) if not grades or grade in grades}
        result = []
        for index in range(start, end + 1):
            edges = {edge for place in places for edge in self.edges.get((*place, index), ())
                     if edge[0] in selected and edge[1] in selected}
            if mode == "presence":
                nodes = set().union(*(self.nodes[*place, index] for place in places)) & selected
            else:
                nodes = {node for pair in edges for node in pair}
            result.append(Graph(frozenset(nodes), frozenset(edges)))
        return result
