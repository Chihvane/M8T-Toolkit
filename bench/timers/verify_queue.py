"""Check anonymized observations from one M8T. Does not contact the device."""
import csv
import hashlib
from pathlib import Path
from statistics import median
import math

ROOT = Path(__file__).resolve().parent
DIGESTS = {
    "Stress.java": "674ab904d3f33ec4e1ac2058a46c7d894db2b5a7c9f5cc6665f70b6d6346cbf7",
    "QueueMeter.java": "99fc76d20f84a8f7561c43aedadef8f133993203d4bb183a3a8406995f776453",
    "queue_stress.csv": "739b075f70941c82ccf51a267e376799becd267f72828c84ba33ddc0efb1f2ae",
    "queue_samples.csv": "fcbe72210d32c96168548529585ab470617ca42905f365fbab604a9fac89f019",
}
GROUPS = ["stock", "before", "after"]
ORDER = GROUPS + GROUPS[::-1]
MODES = ["normal", "expire", "zero", "explicit", "longer"]
LABELS = "group round mode keep_ms elapsed_ns cpu_ns schedules cancel_ns empty_ns".split()
LAGS = ["lag_ns_%02d" % i for i in range(24)]


def require(value, detail):
    if not value:
        raise ValueError(detail)


def read(name, header):
    with (ROOT / name).open(encoding="ascii", newline="") as src:
        data = csv.DictReader(src)
        require(data.fieldnames == header, "Incorrect columns")
        return list(data)


def validate(samples, stress):
    require([r["group"] for r in stress] == GROUPS, "Incomplete regression groups")
    for row in stress:
        require(None not in row and row["tests"] == "14" and row["checks"] == "143"
                and int(row["elapsed_ms"]) > 0, "Incomplete regression")
    require(len(samples) == 30, "Expected six rounds")
    result = {g: {m: [] for m in MODES} for g in GROUPS}
    for i, row in enumerate(samples):
        j, k = divmod(i, 5)
        mode = MODES[(k - j) % 5]
        require(None not in row and (row["group"], row["round"], row["mode"]) ==
                (ORDER[j], str(j), mode), "Wrong condition or order")
        v = {key: int(row[key]) for key in LABELS[3:] + LAGS}
        require(6_000_000_000 <= v["elapsed_ns"] <= 7_000_000_000 and
                0 <= v["cpu_ns"] <= v["elapsed_ns"] and v["schedules"] >= 0, "Bad counter")
        require(v["keep_ms"] == (1000 if mode == "longer" else 10), "Wrong timeout")
        for key in ("empty_ns", "cancel_ns"):
            require(v[key] == -1 if mode == "normal" else 0 < v[key] <= 3_500_000_000,
                    "Unexpected worker lifetime")
        require(min(v[key] for key in LAGS) >= 0, "Premature task")
        result[ORDER[j]][mode].append(v)
    return result


def timings(values):
    xs = sorted(n / 1e6 for n in values)
    return "n=%d median=%.3f p95=%.3f max=%.3f ms" % (
        len(xs), median(xs), xs[math.ceil(.95 * len(xs)) - 1], max(xs))


def main():
    for name, digest in DIGESTS.items():
        raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        require(hashlib.sha256(raw).hexdigest() == digest, "Changed file " + name)
    samples = read("queue_samples.csv", LABELS + LAGS)
    stress = read("queue_stress.csv", "group tests checks elapsed_ms".split())
    groups = validate(samples, stress)
    print("Regression checks", sum(int(row["checks"]) for row in stress),
          "measured tasks", len(samples) * len(LAGS))
    for group, modes in groups.items():
        print(group)
        for name, pair in modes.items():
            t = sum(r["elapsed_ns"] for r in pair)
            print("  %-8s schedules/s=%6.2f one-core CPU=%5.3f%%" %
                  (name, sum(r["schedules"] for r in pair) * 1e9 / t,
                   sum(r["cpu_ns"] for r in pair) * 100 / t))
        focus = [r for name in ("expire", "zero", "explicit") for r in modes[name]]
        print("  Immediate     ", timings(r[key] for r in focus for key in LAGS[::2]))
        print("  25 ms excess  ", timings(r[key] for r in focus for key in LAGS[1::2]))
        print("  Empty exit    ", timings(r["empty_ns"] for r in focus))
        print("  Cancel exit   ", timings(r["cancel_ns"] for r in focus))


if __name__ == "__main__":
    main()
