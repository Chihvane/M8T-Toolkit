"""Offline checks for M8T Quick. No device, Android SDK or third-party modules needed."""
import csv
from pathlib import Path
from statistics import median
import tempfile
import xml.etree.ElementTree as ET

import build


def policy_tests():
    build.check_manifest()
    original = build.MANIFEST
    key = build.ANDROID + "name"
    with tempfile.TemporaryDirectory() as folder:
        try:
            build.MANIFEST = Path(folder) / "test.xml"
            for mutation in ("network", "entry", "visibility", "home", "service", "alias", "missing"):
                tree = ET.parse(original)
                root = tree.getroot()
                app = root.find("application")
                direct = app.find("activity[@" + key + "='.DirectActivity']")
                if mutation == "network":
                    ET.SubElement(root, "uses-permission", {key: "android.permission.INTERNET"})
                elif mutation == "entry":
                    ET.SubElement(direct, "intent-filter")
                elif mutation == "visibility":
                    direct.set(build.ANDROID + "exported", "true")
                elif mutation == "home":
                    item = app.find("activity/intent-filter/category")
                    item.set(key, "android.intent.category.HOME")
                elif mutation == "missing":
                    app.remove(direct)
                else:
                    ET.SubElement(app, "service" if mutation == "service" else "activity-alias",
                                  {key: ".Unknown"})
                tree.write(build.MANIFEST)
                try:
                    build.check_manifest()
                except ValueError:
                    continue
                raise ValueError("Manifest accepted a forbidden change: " + mutation)
        finally:
            build.MANIFEST = original
    print("Manifest validated. All seven prohibited changes rejected.")


def samples():
    with (build.ROOT / "measurements.csv").open(encoding="ascii", newline="") as data:
        reader = csv.DictReader(data)
        header = "entry trial source target command_ms source_pause_ms target_resume_ms home_resumes focus_ok"
        if reader.fieldnames != header.split():
            raise ValueError("Unexpected columns")
        rows = list(reader)
    if len(rows) != 6:
        raise ValueError("Expected six deliveries")
    for mode, group in [("list", rows[:3]), ("direct", rows[3:])]:
        timings = []
        intervals = []
        for i, r in enumerate(group, 1):
            source = "quick" if mode == "direct" else ("launcher3" if i == 1 else "settings")
            target = "settings" if mode == "direct" else "quick"
            expected = (mode, str(i), source, target, "0", "1")
            if (r["entry"], r["trial"], r["source"], r["target"], r["home_resumes"], r["focus_ok"]) != expected:
                raise ValueError("Unexpected route, Home resume or focus")
            start = int(r["source_pause_ms"])
            end = int(r["target_resume_ms"])
            if not (0 < int(r["command_ms"]) and 0 <= start <= end):
                raise ValueError("Inconsistent command or lifecycle timing")
            timings.append(end)
            intervals.append(end - start)
        print(mode, "median command start to target resume (ms)", median(timings),
              "median pause to resume (ms)", median(intervals), "focus OK", len(group))


if __name__ == "__main__":
    policy_tests()
    samples()
