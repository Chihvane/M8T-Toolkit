"""Recompute the four groups in bench/SCROLL.md offline."""
import csv
from math import isfinite
from pathlib import Path
from statistics import median

PLANS = {"renderer": "G1 V1 V2 G2 V3 G3 G4 V4", "redraw": "G1 F1 F2 G2"}
ROOT = Path(__file__).parent


def require(valid):
    if not valid:
        raise ValueError("Inconsistent scroll reference")


def main():
    with (ROOT / "present.csv").open(newline="", encoding="ascii") as src:
        raw = list(csv.DictReader(src))
    rows = [{k: v if k in ("trial", "block") else float(v) if k.endswith("_ms") else int(v)
             for k, v in r.items()} for r in raw]
    expected = [(name, key, i) for name, order in PLANS.items()
                for key in order.split() for i in range(1, 5)]
    require([(r["trial"], r["block"], r["swipe"]) for r in rows] == expected)
    for r in rows:
        require(all(isfinite(v) and 0 <= v < 10000 for k, v in r.items() if k.endswith("_ms")))
        require(0 < r["draw50_ms"] <= r["present50_ms"] <= r["present95_ms"])
        require(0 <= r["missed"] <= r["known"] <= 41 and r["first_late"] in (-1, 0, 1))
        require(r["first_late"] <= r["missed"] and (r["first_late"] != -1 or r["known"] < 41))
        require((r["first_budget_ms"] == 0) == (r["first_late"] == -1))
        require(0 < r["next_budget_ms"] < 1000 and r["first_draw_ms"] > 0)
        require(0 <= r["spaced"] <= r["gaps25"] <= 40)
        require((r["max_gap_ms"] > 25) == bool(r["gaps25"]))
    for name, plan in PLANS.items():
        for mode in sorted(set(k[0] for k in plan.split()), reverse=True):
            group = [r for r in rows if r["trial"] == name and r["block"][0] == mode]
            for i in range(0, len(group), 4):
                for k in ("cold_ms", "initial_frame_ms", "main_wait_ms", "io_some_ms"):
                    require(len({g[k] for g in group[i:i+4]}) == 1)

            def total(k):
                return sum(r[k] for r in group)

            def mid(k):
                return round(median(r[k] for r in group), 3)

            starts = [r["first_late"] for r in group if r["first_late"] != -1]
            first = median(r['first_budget_ms'] for r in group if r['first_budget_ms'])
            print(f"{name} {mode} | first budget {first:.3f} ms | next budget {mid('next_budget_ms')} ms | "
                  f"first draw {mid('first_draw_ms')} ms | next draw {mid('next_draw_ms')} ms")
            print(f"{name} {mode} | cold {mid('cold_ms')} ms | start wait {mid('main_wait_ms')} ms | "
                  f"first missed {sum(starts)}/{len(starts)} | all missed {total('missed')}/{total('known')} | "
                  f"presentation gaps {total('gaps25')}/{40*len(group)} | spaced {total('spaced')} | "
                  f"draw {mid('draw50_ms')} ms | present {mid('present50_ms')} ms | "
                  f"over 40 ms {sum(r['present50_ms'] > 40 for r in group)}/{len(group)}")


if __name__ == "__main__":
    main()
