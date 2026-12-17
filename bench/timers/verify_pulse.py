# SPDX-License-Identifier: MIT
"""Recompute both periodic experiments locally. No Android tools required."""
import csv
import hashlib
from pathlib import Path

from verify_queue import MODES, ORDER, require, timings

ROOT = Path(__file__).resolve().parent
DIGESTS = {
    "pulse.csv": "1074e79e8f11cf75a3ed2a1b6db4ced6637227acfcc71223caf70e0245c454bb",
    "session.csv": "e563c1e889cc84e78123f1d662edfaff2e1a9b5652e39fab2421f2b0ce173b93",
    "Pulse.java": "9db90f59052c755c9ecb0006891f0cb3886b15feb3ba10e58d0f023e368f80b3",
    "../../session-timers/SessionProbe.java": "00e57326ba2dfc7e7555cb461f467b9cac62967565a59c175990a55f41a8de26",
    "../../session-timers/SessionTimers.java": "b6e9c5d80493b9f57612eed148d6527f00e5d7fccda0cd9fd5926621e0299404",
    "../../session-timers/SessionTimersTest.java": "45372eeef9ba17fb747aa6edbc906019b212a92549e98b685aae6f0deec2de00",
}
LAGS = ["lag_upper_ns_" + str(i) for i in range(8)]
SHORT = ["expire", "zero", "explicit"]


def validate(data, library):
    header = ["group", "round", "mode", "period_ms" if library else "keep_ms",
              "elapsed_ns", "cpu_ns", "schedules", "width_ns"]
    if library:
        header.append("close_ns")
    header += LAGS
    require(len(data) == (8 if library else 30), "Missing samples")
    grouped = {}
    for i, raw in enumerate(data):
        require(list(raw) == header and None not in raw.values(), "Malformed row")
        r, pos = divmod(i, 2 if library else 5)
        mode = (["timeout", "session"][(r + pos) % 2] if library else MODES[(pos - r) % 5])
        group = "probe" if library else ORDER[r]
        require((raw["group"], raw["round"], raw["mode"]) == (group, str(r), mode), "Unexpected order")
        row = {key: int(raw[key]) for key in header[3:]}
        if library:
            period = [900, 1100, 1100, 900][r]
            require(row["period_ms"] == period and 0 < row["close_ns"] < 3_000_000_000, "Session mismatch")
        else:
            period = 1000
            require(row["keep_ms"] == (5000 if mode == "longer" else 10), "Wrong keep-alive")
        require(abs(row["elapsed_ns"] - period * 6_000_000) < 150_000_000, "Clock mismatch")
        require(0 <= row["cpu_ns"] <= row["elapsed_ns"] and row["schedules"] >= 6, "Bad counters")
        require(0 <= row["width_ns"] < 100_000, "Uncertain deadline")
        require(all(row["width_ns"] <= row[k] < period * 1_000_000 for k in LAGS), "Invalid callback")
        grouped.setdefault((group, mode), []).append(row)
    return grouped


def describe(label, rows):
    seconds = sum(row["elapsed_ns"] for row in rows) / 1e9
    rate = sum(row["schedules"] for row in rows) / seconds
    cpu = sum(row["cpu_ns"] for row in rows) / 1e7 / seconds
    lag = timings(row[k] for row in rows for k in LAGS[2:])
    print(f"{label:18} /s={rate:6.2f}  one core={cpu:5.3f}%  lag upper bound {lag}")
    if "close_ns" in rows[0]:
        print("  shutdown", timings(row["close_ns"] for row in rows))


def load(name):
    with (ROOT / name).open(encoding="ascii", newline="") as source:
        return list(csv.DictReader(source))


def main():
    for name, expected in DIGESTS.items():
        digest = hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        require(digest == expected, "Modified input " + name)
    pulse = validate(load("pulse.csv"), False)
    session = validate(load("session.csv"), True)
    for group in ORDER[:3]:
        for mode in MODES:
            describe(group + "/" + mode, pulse[group, mode])
        describe(group + "/short", [row for mode in SHORT for row in pulse[group, mode]])
    for (_, mode), rows in session.items():
        describe("AAR/" + mode, rows)
        for period in (900, 1100):
            describe(f"  {period} ms", [r for r in rows if r["period_ms"] == period])
    print("304 calls, 228 measured after warmup. Separate pools and experiments.")


if __name__ == "__main__":
    main()
