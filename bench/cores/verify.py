"""Check reference measurements and print stage medians. No device or network access."""
import csv
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent


def require(value, message):
    if not value:
        raise ValueError(message)


def rows(file):
    with (ROOT / file).open(encoding="ascii", newline="") as source:
        return [{k: v if k == "mode" else int(v) for k, v in row.items()}
                for row in csv.DictReader(source)]


def launches():
    runs, samples = rows("launch.csv"), rows("cores.csv")
    require([r["trial"] for r in runs] == list(range(1, 9)), "Unexpected order")
    require([r["sampled"] for r in runs] == [0, 1, 1, 0, 1, 0, 0, 1], "Missing controls")
    require(len(samples) == 324, "Incomplete sample count")
    for flag in (0, 1):
        times = [r["total_ms"] for r in runs if r["sampled"] == flag]
        print(f"sampled={flag} | mean {mean(times):.2f} ms | median {median(times):.2f} ms")
    windows = [[], []]
    for r in runs:
        trial = r["trial"]
        require(0 < r["spawn_ms"] < r["bind_ms"] < r["display_ms"] <= r["shell_ms"], "Event order")
        series = [s for s in samples if s["trial"] == trial]
        if not r["sampled"]:
            require(not series and not r["observer_ns"], "Unexpected observer")
            continue
        require(len(series) == 81 and 0 < r["observer_ns"] < 85000000, "Cost or length")
        times = [s["offset_us"] for s in series]
        require(all(15000 < y-x < 35000 for x, y in zip(times, times[1:])), "Sampling interval")
        require(all(2 <= s["active"] <= 4 and 2 <= s["need"] <= 4 and 0 <= s["read_us"] < 10000
                    for s in series), "Invalid counters")
        first = next((j for j, s in enumerate(series) if s["active"] == 4), -1)
        require(first > 0 and series[first-1]["active"] == 2 and times[first] > 0, "Transition")
        reference = r["display_ms"] - r["total_ms"]
        for group, origin in zip(windows, (0, reference * 1000)):
            group.extend(s["active"] for s in series if 0 <= s["offset_us"]-origin < 400000)
        print(f"Trial {trial} | 2 to 4 between {times[first-1]/1000:.1f} and "
              f"{times[first]/1000:.1f} ms | first 4 at ~{times[first]/1000-reference:.1f} ms "
              "relative to estimated launch")
    for label, values in zip(("command", "estimated start"), windows):
        print(f"First 400 ms from {label} | four active {values.count(4)}/{len(values)} samples")


def bench(file, n):
    runs = rows(file)
    sequence = "ABDC" if file == "acceptance.csv" else "ABDCBCADCDBADACB"
    require("".join(r["mode"] for r in runs) == sequence, "Order changed")
    require(sum(n-r["matched"] for r in runs) == (1 if n == 90 else 0), "Unmatched frame count")
    for i, r in enumerate(runs):
        require(i == r["round"] and r["planned"] == n and not (r["invalid"] or r["dropped"]),
                "Invalid phase or frame data")
        require(0 <= r["missed"] <= r["matched"] <= n and r["matched"] >= n-1, "Missing frames")
        require(0 < r["frame50"] <= r["frame95"] <= r["frame100"], "Frame quantile order")
        require(0 < r["work50"] <= r["work95"] and 0 < r["gap95"] <= r["gap100"], "Timing")
        require(0 <= r["gaps25"] < n and (r["gap100"] > 25000000) == bool(r["gaps25"]), "Gaps")
        require(min(r[k] for k in ("queued", "little", "big")) >= 0, "Negative counter")
        require(r["elapsed"] > r["span"] > 0 and r["jobs"] > 0, "Invalid throughput")
        if n == 48:
            require(r["matched"] == r["window"] == n and r["wlate"] == r["missed"], "Frame window")
    for mode in "ABCD":
        g = [r for r in runs if r["mode"] == mode]

        def ms(key):
            return median(r[key] for r in g) / 1e6

        def total(key):
            return sum(r[key] for r in g)

        rate = median(r["jobs"]*1e9/r["elapsed"] for r in g)
        print(f"{file} {mode} | work {ms('work50'):.3f} ms | frame p95 {ms('frame95'):.3f} ms | "
              f"late {total('missed')}/{total('matched')} | gaps {total('gaps25')} | "
              f"queued {ms('queued'):.3f} ms | ticks {total('little')}/{total('big')} | "
              f"jobs/s {rate:.1f}")


if __name__ == "__main__":
    launches()
    bench("light.csv", 90)
    bench("load.csv", 48)
    bench("acceptance.csv", 48)
