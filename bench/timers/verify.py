"""Reproduce the reference measurements offline. No ADB or network access."""
import csv
import hashlib
import io
import math
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
HASHES = {
    "idle.csv": "501aad9f5568751d623d7d787fa3d2bc182a3c090a3aa54598e0076313f73837",
    "jobs.csv": "ff86409decfefca37e030e58011dd85e39af14f62c99e47badaf3e8d3095934a",
    "TimerCheck.java": "6ecb21c58a7c602bb8d03dd39ef71e85dd2949188df5167a58f8479071c40baa",
}
PROFILES = {
    "normal": (1, 0, 10000), "expire": (1, 1, 10000), "zero": (0, 0, 10000),
    "expire1s": (1, 1, 1000000), "zero1s": (0, 0, 1000000),
    "expire10s": (1, 1, 10000000), "explicit10ms": (1, 1, 10000),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def data(name):
    blob = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(blob).hexdigest() == HASHES[name], name + " reference checksum")
    return blob


def rows(name):
    for row in csv.DictReader(io.StringIO(data(name).decode("ascii"))):
        group = row.pop("group")
        values = {k: int(v) for k, v in row.items()}
        require(group in PROFILES and values["run"] in range(3), "unexpected group")
        require(min(values.values()) >= 0, "negative counter or early job")
        yield group, values


def verify():
    data("TimerCheck.java")
    idle = {}
    for group, r in rows("idle.csv"):
        key = (group, r["run"])
        require(key not in idle and 10.9e9 < r["elapsed_ns"] < 11.5e9, "idle period")
        require((r["core_threads"], r["expiry"], r["keepalive_us"]) == PROFILES[group], "configuration")
        idle[key] = r
    jobs = {}
    for group, r in rows("jobs.csv"):
        key = (group, r["run"], r["pair"])
        require(key not in jobs and r["pair"] in range(12), "duplicate or invalid pair")
        jobs[key] = r
    require(len(idle) == 21 and len(jobs) == 252, "incomplete trial")
    print("Group        | dispatch/s | one core % | immediate ms | extra ms after 25 ms")
    print("             |            |            | median / p95 / maximum per job type")
    for label in PROFILES:
        samples = [v for k, v in idle.items() if k[0] == label]
        duration = sum(v["elapsed_ns"] for v in samples)
        freq = sum(v["schedules"] for v in samples) * 1e9 / duration
        cpu = sum(v["cpu_ns"] for v in samples) * 100 / duration
        print(f"{label:12} | {freq:10.4f} | {cpu:10.5f}", end="")
        for metric in ("immediate_ns", "delay25_excess_ns"):
            values = sorted(v[metric] / 1e6 for k, v in jobs.items() if k[0] == label)
            p95 = values[math.ceil(len(values)*0.95)-1]
            print(f" | {median(values):.3f} / {p95:.3f} / {max(values):.3f}", end="")
        print()


if __name__ == "__main__":
    verify()
