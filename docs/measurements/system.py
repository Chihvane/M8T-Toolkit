"""Recalculate the single-device reference contrasts. No device or network needed."""
import csv
import hashlib
import io
from decimal import Decimal
from pathlib import Path

raw = Path(__file__).with_name("system.csv").read_bytes().replace(b"\r\n", b"\n")
if hashlib.sha256(raw).hexdigest() != "58c4546e94a9e2dcc856640ab77ff01885245deb992a03454eff755a219630d0":
    raise SystemExit("Unexpected reference data. Check the input file.")
data = list(csv.DictReader(io.StringIO(raw.decode("ascii"))))


def mean(rows, field):
    return sum(Decimal(r[field]) for r in rows)/len(rows)


def summary(name, setting, count):
    group = [r for r in data if r["experiment"] == name and r["setting"] == setting]
    if len(group) != count or len({r["trial"] for r in group}) != count:
        raise SystemExit("Trial count or ID mismatch")
    ms = None
    parts = [name, setting, f"n={count}"]
    if group[0]["ms"]:
        ms = mean(group, "ms")
        parts.append(f"{ms:.2f} ms")
    if group[0]["pss_mib"]:
        parts.append(f'{mean(group, "pss_mib"):.2f} MiB')
    if group[0]["frames"]:
        n = sum(int(r["frames"]) for r in group)
        j = sum(int(r["janky"]) for r in group)
        parts.append(f"{j}/{n} ({j/n:.2%})")
    print(" | ".join(parts))
    return ms


if __name__ == "__main__":
    for title, first, last, n in [
        ("settings_start", "verify", "speed", 6),
        ("apple_start", "speed-profile", "speed", 2),
        ("apple_into", "original", "half", 2),
        ("apple_home", "original", "half", 2),
        ("launcher_roundtrip", "speed-profile", "speed", 5),
    ]:
        a, b = summary(title, first, n), summary(title, last, n)
        if a:
            print(f"Time change (negative is faster) {(b-a)/a:+.1%}")

    starts = Path(__file__).with_name("launch.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(starts).hexdigest() != "b8fdcfdb76044bac31adf63304d08b931b3610fe14be9f7e9a09d05d59f141f2":
        raise SystemExit("Unexpected launch data")
    samples = list(csv.DictReader(io.StringIO(starts.decode("ascii"))))
    for key in ("total_add", "total_reset", "cpu_add"):
        print(key, sum(int(row[key]) for row in samples))
    for key in ("first_add_ms", "add18_ms", "reset_delay_ms"):
        values = [int(row[key]) for row in samples]
        print(key, min(values), max(values))

    cache = Path(__file__).with_name("cache.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(cache).hexdigest() != "6699011931423483b33cfb45a33a2f8d6a69e59b04966074fd9703d49492d709":
        raise SystemExit("Unexpected cached-process data")
    points = list(csv.DictReader(io.StringIO(cache.decode("ascii"))))
    for delay, flag in [("600000","0"),("120000","0"),("120000","1")]:
        window = [p for p in points if p["timeout_ms"] == delay and p["frozen"] == flag]
        seconds = Decimal(window[-1]["elapsed_s"]) - Decimal(window[0]["elapsed_s"])
        cpu_ns = int(window[-1]["main_ns_delta"]) - int(window[0]["main_ns_delta"])
        if flag == "1" and len({p["process_ticks_delta"] for p in window}) != 1:
            raise SystemExit("Unexpected CPU during frozen window")
        print(f"{delay} ms | frozen={flag} | {seconds:.2f} s | main thread {cpu_ns/seconds/10**7:.2f}% of one core")
