"""Verify the public aggregate against an Excel questionnaire export."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from algorithm.contract import read_json, require

NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
MULTI = {
    "usual_locations": "H I J K L", "dining_periods": "M N O P Q R S T U V W X Y",
    "perceived_crowded_locations": "AA AB AC AD AE AF", "dining_problems": "AK AL AM AN AO AP AQ AR AS AT",
    "choice_factors": "AU AV AW AX AY AZ BA BB BC", "window_preferences": "BD BE BF BG BH BI BJ BK BL",
    "adjustment_intentions": "BO BP BQ BR BS BT BU",
    "feature_demands": "BW BX BY BZ CA CB CC CD CE CF CG CH",
}
SINGLE = {
    "grade": "G", "crowding_frequency": "Z", "acceptable_total_wait": "AJ", "meal_spending": "BM",
    "crowding_response": "BN", "platform_intention": "BV",
}
WAITS = ("AG", "AH", "AI")


def read_answers(path):
    allowed = {"B", *SINGLE.values(), *WAITS, *(col for cols in MULTI.values() for col in cols.split())}
    with ZipFile(path) as workbook:
        def text(node):
            return "".join(t.text or "" for t in node.findall(".//x:t", NS))
        shared = [text(node) for node in ET.fromstring(workbook.read("xl/sharedStrings.xml"))] if (
            "xl/sharedStrings.xml" in workbook.namelist()) else []
        rows = []
        for row in ET.fromstring(workbook.read("xl/worksheets/sheet1.xml")).findall(".//x:sheetData/x:row", NS):
            values = {}
            for cell in row:
                column = re.match("[A-Z]+", cell.attrib["r"])[0]
                if column not in allowed:
                    continue
                value = cell.findtext("x:v", namespaces=NS)
                values[column] = shared[int(value)] if cell.get("t") == "s" else (value or text(cell))
            rows.append(values)
        return rows[0], rows[1:]


def frequency(row, col, allowed):
    value = int(row[col])
    require(value in allowed, f"Unexpected answer code in {col}")
    return value


def audit(workbook, summary):
    header, rows = read_answers(workbook)
    n = len(rows)
    require(n == summary["sample_size"], "Sample size mismatch")
    dates = set()
    for row in rows:
        try:
            day = datetime(1899, 12, 30) + timedelta(days=float(row["B"]))
        except ValueError:
            day = datetime.strptime(row["B"].split()[0].replace("/", "-"), "%Y-%m-%d")
        dates.add(day.date().isoformat())
    require(dates == {summary["survey_date"]}, "Survey date mismatch")
    seen = 0
    def verify(item, count, base):
        nonlocal seen
        percent = (Decimal(count) * 100 / base).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        require((item["count"], item["denominator"], Decimal(str(item["percent"]))) == (count, base, percent),
                f"Aggregate differs from Excel: {item['label']}")
        seen += 1
    questions = summary["questions"]
    require(set(questions) == {*MULTI, *SINGLE, "wait_at_least_10_min"}, "Unexpected question keys")
    for key, columns in MULTI.items():
        items = questions[key]["items"]
        cols = columns.split()
        require(len(items) == len(cols) and questions[key]["denominator"] == n, f"Invalid {key} options")
        for col, item in zip(cols, items, strict=True):
            require(header[col].endswith(f"({item['label']})"), f"Column label mismatch: {col}")
            verify(item, sum(frequency(row, col, (0, 1)) for row in rows), n)
    for key, col in SINGLE.items():
        items = questions[key]["items"]
        counts = Counter(frequency(row, col, range(1, len(items) + 1)) for row in rows)
        require(questions[key]["denominator"] == n, f"Invalid {key} denominator")
        for i, item in enumerate(items, 1):
            verify(item, counts[i], n)
    for i, (col, item) in enumerate(zip(WAITS, questions["wait_at_least_10_min"]["items"], strict=True)):
        counts = Counter(frequency(row, col, range(1, 6 + bool(i))) for row in rows)
        verify(item, sum(counts[j] for j in (3, 4, 5)), n - counts[6])
    indicators = {
        "frequent_crowding": lambda r: r["Z"] in {"1", "2"},
        "willing_to_use": lambda r: r["BV"] in {"1", "2"},
        "at_least_one_wait_10_min": lambda r: any(r[c] in {"3", "4", "5"} for c in WAITS),
        "acceptable_total_wait_up_to_10_min": lambda r: r["AJ"] in {"1", "2"},
        "switch_on_campus": lambda r: r["BN"] in {"2", "3", "4"},
    }
    for key, condition in indicators.items():
        verify(summary["highlights"][key], sum(condition(row) for row in rows), n)
    return n, seen


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    print("Verified %d responses and %d aggregate values" % audit(args.workbook, read_json(args.summary)))
