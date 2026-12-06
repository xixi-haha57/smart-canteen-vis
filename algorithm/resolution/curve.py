"""Paper sliding-window correction and prominence ranking."""

from scipy.signal import find_peaks, peak_prominences

from .bottleneck import bottleneck


def diagram(intervals, layer_count):
    # All elementary moves into the next snapshot share its observation index
    # in the reference notebook. Its Tmax is the exclusive observation bound.
    horizon = (layer_count + 1) // 2
    return [((bar.birth + 1) // 2,
             horizon if bar.stop == layer_count else (bar.stop + 1) // 2) for bar in intervals]


def peaks(curve, maximum=5):
    values = [point["scoreSeconds"] for point in curve]
    indices, _ = find_peaks(values)
    prominence = peak_prominences(values, indices)[0]
    order = sorted(zip(indices, prominence), key=lambda p: (-p[1], p[0]))
    return [{**curve[i], "prominenceSeconds": float(p)} for i, p in order[:maximum] if p > 0 and values[i] > 0]


def suggestion(resolutions, diagrams, interval_seconds):
    curve = []
    for i, (left, right) in enumerate(zip(resolutions, resolutions[1:])):
        distance = bottleneck(diagrams[i], diagrams[i + 1]) * interval_seconds
        shift = (right - left) * interval_seconds / 2
        curve.append({"leftSteps": left, "rightSteps": right, "distanceSeconds": distance,
                      "shiftSeconds": shift, "scoreSeconds": max(0, distance - shift)})
    return curve
