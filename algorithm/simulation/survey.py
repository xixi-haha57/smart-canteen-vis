"""Translate anonymous response frequencies into documented simulation assumptions."""

from hashlib import sha256
import json

SCENARIO = "survey_informed_lunch"


def configure(base, survey_path, *, pressure=False):
    raw = survey_path.read_bytes()
    survey = json.loads(raw)
    if survey["source_type"] != "survey":
        raise ValueError("Expected a survey aggregate")
    questions = survey["questions"]

    def counts(key, indices):
        return [questions[key]["items"][i]["count"] for i in indices]

    profile = {
        "datasetId": survey["dataset_id"], "summarySha256": sha256(raw).hexdigest(),
        # Open-ended lunch bins are explicitly truncated for simulation.
        "arrivalBins": [[0, 600], [600, 2400], [2400, 4200], [4200, 6000],
                        [6000, 7800], [7800, 9600]],
        "arrivalWeights": counts("dining_periods", range(1, 7)),
        "gradeWeights": [1, 1, 1],
        "windowWeights": [sum(counts("window_preferences", [0, 2, 3, 4, 5])),
                          *counts("window_preferences", [1, 6])],
        "priceBudgets": [7, 10, 14, 18, 22],
        "budgetWeights": counts("meal_spending", range(5)),
        "assumedWindowPrices": {"rice": 14, "noodle": 11, "light": 16},
        "waitToleranceSeconds": [300, 450, 750, 1050, 1350],
        "waitWeights": counts("acceptable_total_wait", range(5)),
        "reselectShare": questions["crowding_response"]["items"][1]["count"] / survey["sample_size"],
        "participationShare": questions["adjustment_intentions"]["items"][0]["count"] / survey["sample_size"],
        "participationOffsets": [-600, 600],
        "servicePressureMultiplier": 1.5 if pressure else 1,
        **base.get("surveyProfile", {}),
    }
    config = {**base, "start": "10:50:00", "studentCount": 300, "canteenCount": 1, "surveyProfile": profile}
    if profile["servicePressureMultiplier"] != 1:
        config["windowTypes"] = [
            {**w, "serviceSeconds": [round(s * profile["servicePressureMultiplier"]) for s in w["serviceSeconds"]]}
            for w in base["windowTypes"]
        ]
    return config
