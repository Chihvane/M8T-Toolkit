"""Recompute the two M8T route experiments from relative observations. Offline only."""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
ORDER = "RIIFFRIRRFFIFRRIIF"
WARM = [method + str(i) for i, method in enumerate(ORDER)]
STARTS = ["first", *WARM, "cold0", "cold1"]


def require(condition, what):
    if not condition:
        raise ValueError(what)


def load(filename, fields):
    with (ROOT / filename).open(encoding="ascii", newline="") as f:
        reader = csv.DictReader(f)
        require(reader.fieldnames == fields.split(), "header " + filename)
        result = []
        for row in reader:
            require(None not in row and None not in row.values(), "width " + filename)
            result.append({k: v if k in ("trial", "target") else int(v) if v else None
                           for k, v in row.items()})
        return result


def target(name):
    return "settings" if name in WARM and int(name[1:]) % 2 == 0 else "smooth"


def check_bus():
    trials = load("starts.csv", "trial target source_pause_ms target_resume_ms new_intent "
                  "cpu_errors ddr_errors first_ddr_error_ms reader_cpu_ns reader_elapsed_ns")
    require([e["trial"] for e in trials] == STARTS, "start sequence")
    series = defaultdict(list)
    for sample in load("bus.csv", "trial ms ddr big_khz active_big"):
        series[sample["trial"]].append(sample)
    require(set(series) == set(STARTS), "sampling runs")
    reader = []
    low = []
    for trial in trials:
        key = trial["trial"]
        require(trial["target"] == target(key), "target")
        require(0 <= trial["source_pause_ms"] <= trial["target_resume_ms"], "timeline")
        require(trial["new_intent"] in (0, 1), "intent flag")
        span = trial["reader_elapsed_ns"]
        require(3900000000 <= span <= 4200000000 and 0 < trial["reader_cpu_ns"] < span, "clock")
        reader.append(100 * trial["reader_cpu_ns"] / span)
        rows = series[key]
        require(len(rows) in (57, 58), "coverage")
        require(all(a["ms"] < b["ms"] for a, b in zip(rows, rows[1:])), "non-increasing time")
        require(all(-750 <= r["ms"] < 400 and 0 < r["ddr"] <= 1804000 and
                    0 < r["big_khz"] <= 2016000 and 0 < r["active_big"] <= 4 for r in rows), "range")
        baseline = [r for r in rows if r["ms"] < 0]
        foreground = [r for r in rows if r["ms"] >= 0]
        require(len(baseline) >= 35 and len(foreground) >= 18, "phase")
        require(max(r["ddr"] for r in foreground) == 1804000, "DDR peak")
        require(max(r["big_khz"] for r in foreground) == 2016000, "CPU peak")
        require(max(r["active_big"] for r in foreground) == 4, "big cores")
        first = next(r["ms"] for r in foreground if r["ddr"] == 1804000)
        error = trial["first_ddr_error_ms"]
        require((trial["ddr_errors"], trial["cpu_errors"]) ==
                ((0, 4) if key in WARM else (1, 12)), "HAL observations")
        if key in WARM:
            require(error is None, "unexpected error time")
            if all(r["ddr"] < 1804000 for r in baseline):
                low.append((key, first, first - trial["source_pause_ms"]))
        else:
            require(0 <= error < 400, "error time")
            print(key, "first DDR error, first top sample (ms)", error, first)
    require(len(low) == 14, "precondition")
    print("Warm without a top sample in the baseline", len(low))
    print("First top sample (ms)", min(r[1] for r in low), median(r[1] for r in low),
          max(r[1] for r in low))
    print("Median sampler thread CPU, one core (%)", round(median(reader), 2))


def check_switches():
    screens = load("switches.csv", "trial target pause resume switch_ms present_us earliest_us "
                   "valid old sf_n new_intent")
    require([r["trial"] for r in screens] == ["first", *WARM], "presentation sequence")
    for r in screens:
        require(r["target"] == target(r["trial"]) and r["new_intent"] in (0, 1), "route")
        require(0 < r["pause"] < r["resume"] and
                abs(r["resume"] - r["pause"] - r["switch_ms"]) <= 3, "cross-clock check")
        require(r["valid"] == 1 and r["sf_n"] > 0, "missing first frame")
        require(0 < r["earliest_us"] <= r["present_us"] <= 1100000, "presentation")
    print("Target, route, n, median resume and presentation (ms), new intents")
    for app in ("settings", "smooth"):
        for via in ("I", "R", "F"):
            group = [r for r in screens[1:] if r["target"] == app and r["trial"][0] == via]
            require(len(group) == 3, "missing route")
            print(app, via, len(group), median(r["switch_ms"] for r in group),
                  round(median(r["present_us"] for r in group) / 1000, 1),
                  sum(r["new_intent"] for r in group))


if __name__ == "__main__":
    check_bus()
    check_switches()
