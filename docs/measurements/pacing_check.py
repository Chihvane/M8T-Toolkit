"""Recompute the published, anonymous stock Settings crossover. Python 3.10+, offline."""
import csv
import hashlib
import math
from pathlib import Path
from statistics import median

EXPECTED = "ec563176c27ac79d7b3433ec4e106e9e6667998f24307058214ab82f0864c0b7"
ORDER = "ABBABAABBAABABBA"


def require(value):
    if not value:
        raise ValueError("Coverage, identity or counter mismatch")


def check(data):
    data = data.replace(b"\r\n", b"\n")
    require(hashlib.sha256(data).hexdigest() == EXPECTED)
    rows = list(csv.DictReader(data.decode("ascii").splitlines()))
    require(len(rows) == len(ORDER))
    for i, r in enumerate(rows):
        require(r["mode"] == ORDER[i] and int(r["trial"]) == i+1)
        require(r["dir"] == ("down" if i % 2 else "up"))
        require(all(math.isfinite(float(v)) and float(v) >= 0 for k, v in r.items()
                    if k not in ("dir", "mode")))
        require(int(r["first_late"]) <= int(r["late41"]) <= 41 and int(r["over25"]) <= 40)
        require(0 < float(r["first_swap_ms"]) < float(r["first_present_ms"]))
        require(0 < int(r["samples41"]) <= 180)
        require((float(r["max_gap_ms"]) > 25) == (int(r["over25"]) > 0))
        require(int(r["gpu_min_khz"]) == int(r["gpu_max_khz"]) == 320000)
        require(int(r["other_gpu_residency_ms"]) == 0)
        for cluster in ("big", "little"):
            require(int(r[cluster+"_min_khz"]) < int(r[cluster+"_max_khz"]))
    for mode in "AB":
        batch = [r for r in rows if r["mode"] == mode]
        require(len(batch) == 8 and sum(r["dir"] == "up" for r in batch) == 4)
        print(mode, "gestures", len(batch))
        for name in ("first_swap_ms", "first_present_ms", "present41_ms", "sampler_cpu_ms"):
            print(" median", name, round(median(float(r[name]) for r in batch), 4))
        for name in ("main_little_ticks", "main_big_ticks", "first_late", "late41",
                     "over25", "samples41"):
            print(" total", name, sum(int(r[name]) for r in batch))
        print(" first_present_ms > 40", sum(float(r["first_present_ms"]) > 40 for r in batch))
    print("Verified aggregate rows only. No raw traces are included.")


if __name__ == "__main__":
    check(Path(__file__).with_name("pacing.csv").read_bytes())
