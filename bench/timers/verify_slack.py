"""Verify the bundled M8T control offline. No ADB, network or application data."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
FILES = {
    "slack.txt": "036cab1a5b2faa6f8d85c943031a67b7bf394866d4f480bbf22eb1c42c4c0a54",
    "SlackCheck.java": "72eca9b221e17f1a782edbc5614264d0ef1f397160f50047a0eb69b717007ddf",
}
PROFILES = {"base": 50000, "bg": 50000, "bg50us": 50000, "bg5ms": 5000000,
            "bg40ms": 40000000, "bg1s": 50000, "bgcore": 50000}


def require(condition):
    if not condition:
        raise ValueError("Incomplete or inconsistent control data")


def read(lines):
    require(len(lines) == 295 and lines[-1] == "complete 3 7 504 0")
    seen = set()
    data = defaultdict(list)
    for line in lines[:-1]:
        kind, run, name, *fields = line.split()
        require(run in ("0", "1", "2") and name in PROFILES)
        require(all(v.isdecimal() for v in fields))
        values = list(map(int, fields))
        key = (kind, run, name)
        if kind == "idle":
            require(len(values) == 8 and values[:3] == [
                1, int(name != "bgcore"), 1000000 if name == "bg1s" else 10000])
            cpu, wait, dispatch, voluntary, wall = values[3:]
            require(10e9 < wall < 13e9 and cpu <= wall and voluntary <= dispatch)
        elif kind == "slack":
            require(values == [0 if name == "base" else 10, 50000, 50000, PROFILES[name], 50000])
        else:
            require(kind == "jobs" and len(values) == 3 and 0 <= values[0] < 12)
            key += (values[0],)
        require(key not in seen)
        seen.add(key)
        data[name, kind].append(values)
    return data


def main():
    for file, digest in FILES.items():
        require(sha256((ROOT / file).read_bytes().replace(b"\r\n", b"\n")).hexdigest() == digest)
    data = read((ROOT / "slack.txt").read_text(encoding="ascii").splitlines())
    print("name dispatch/s cpu% immediate_median_ms max_ms late_median_ms max_ms")
    for name in PROFILES:
        idle = data[name, "idle"]
        jobs = data[name, "jobs"]
        require(len(idle) == len(data[name, "slack"]) == 3 and len(jobs) == 36)
        wall = sum(row[7] for row in idle)
        metrics = [sum(row[5] for row in idle)*1e9/wall, sum(row[3] for row in idle)*100/wall]
        metrics.extend(func(row[i] / 1e6 for row in jobs) for i in (1, 2) for func in (median, max))
        print(name, *(f"{n:.3f}" for n in metrics))
    print("Verified 21 workers and 504 task starts")


if __name__ == "__main__":
    main()
