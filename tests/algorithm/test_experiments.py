from algorithm.experiments.scopes import durations, peak_periods
from algorithm.experiments.stagger import METRICS, paired_summary, waiting_times
from scripts.compare_primary_school import author_windows


def test_peak_periods_are_disjoint_and_use_first_maximum_contiguous_run():
    counts = [0, 8, 10, 9, 3, 10, 0]
    rows = [{"timeIndex": 40 + k, "presentCount": count} for k, count in enumerate(counts)]
    peak = peak_periods(rows, 40, 46)
    assert peak["peakIndex"] == 42
    assert peak["threshold"] == 8
    assert peak["periods"] == [
        {"id": "before", "startIndex": 40, "endIndex": 40},
        {"id": "peak", "startIndex": 41, "endIndex": 43},
        {"id": "after", "startIndex": 44, "endIndex": 46},
    ]


def test_waiting_exposes_last_queue_and_cancelled_or_censored_cumulative_load():
    events = [{"studentId": student, "atSecond": time, "event": event, "windowId": "w"}
              for student, time, event in [
                  ("a", 2, "start-queue"), ("a", 6, "cancel-queue"), ("a", 9, "start-queue"),
                  ("a", 12, "start-service"), ("b", 15, "start-queue"),
                  ("a", 17, "seek-seat"), ("a", 22, "start-dining"),
              ]]
    last, seat, service, _, total, censored, active, searching, cancelled = waiting_times(events, 25)
    assert (last, seat, service) == ({"a": 3}, {"a": 5}, {"a": 5})
    assert (total, censored, active, searching, cancelled) == (17, 10, 1, 0, 4)


def test_paired_standard_deviation_is_computed_from_seed_differences():
    rows = [{group: dict.fromkeys(METRICS, value) for group, value in
             (("classRelease", a), ("staggered", b), ("difference", b - a))}
            for a, b in [(5, 3), (9, 7), (3, 1)]]
    stats = paired_summary(rows)["peakPresent"]
    assert stats["difference"] == {"mean": -2, "sd": 0}
    assert stats["classRelease"]["sd"] > 0


def test_comparison_window_matches_author_contact_boundaries_and_censoring():
    groups = list(author_windows([{(0, 1)}, {(1, 2)}, {(2, 3)}, {(3, 4)}], 2))
    assert groups[0] == ((0, 1, 2),)
    assert groups[1] == ((1, 2, 3),)
    assert groups[3] == ((3, 4),)
    assert durations([[0, 2], [1, None]], 4, 20) == {
        "medianSeconds": 40.0, "maxSeconds": 60.0, "rightCensored": 1,
        "cutSeconds": [60, 300, 900, 1800], "bins": [1, 1, 0, 0, 0],
    }
