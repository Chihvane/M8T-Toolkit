"""Verify or regenerate the idle CPU figure from relative counters only. Python 3.10+."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEST = ROOT.parent / "player-idle.svg"
GROUPS = {"A": (120, 13), "B": (30, 41), "C": (15, 41), "D": (120, 27)}


def read():
    data = {}
    with (ROOT / "player_idle.csv").open(encoding="ascii", newline="") as f:
        reader = csv.reader(f)
        if next(reader) != "series,wait_s,elapsed_ms,main_ticks,other_ticks,main_frozen,other_frozen".split(","):
            raise ValueError("Unexpected header")
        for label, *cells in reader:
            wait, ms, m, o, mf, of = map(int, cells)
            if wait != GROUPS[label][0] or min(ms, m, o) < 0 or not {mf, of} <= {0, 1}:
                raise ValueError("Invalid reading")
            data.setdefault(label, []).append((ms, m, o, mf, of))
    if tuple(data) != tuple(GROUPS):
        raise ValueError("Missing group or wrong order")
    for label, series in data.items():
        if len(series) != GROUPS[label][1] or series[0][:3] != (0, 0, 0):
            raise ValueError("Incomplete series")
        for a, b in zip(series, series[1:]):
            if not (a[0] < b[0] <= 201000 and a[1] <= b[1] and a[2] <= b[2]):
                raise ValueError("Clock or counter moved back")
    return data


def cpu(a, b):
    # 100 ticks per second, measured on this reference M8T.
    factor = 1000 / (b[0] - a[0])
    return (b[1] - a[1]) * factor, (b[2] - a[2]) * factor


def figure(groups):
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="666" viewBox="0 0 1020 666" role="img" aria-labelledby="title desc">',
        '<title id="title">Idle CPU use after stopping playback on one M8T</title>',
        '<desc id="desc">Each row begins at its own first sample. Bars show interval CPU on a single-core scale. Circles mark individual samples with both processes frozen. Rows have different lengths.</desc>',
        '<rect width="1020" height="666" rx="16" fill="#f7fafc"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
    ]
    ink, muted, grid = "#102f46", "#426078", "#c8d6df"
    main, other, paused = "#16679b", "#e39b39", "#007765"

    def text(x, y, label, size=16, color=ink, weight=400, anchor="start"):
        lines.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{label}</text>')

    def rect(x, y, width, height, color):
        lines.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}" fill="{color}"/>')

    def dot(x, y):
        lines.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4.4" fill="{paused}"/>')

    text(32, 41, "Idle CPU after playback stopped", 27, ink, 700)
    text(986, 39, "M8T   /   V1.76   /   QQ Music 21.0.7.3", 16, muted, 400, "end")
    rect(33, 65, 15, 15, main)
    text(58, 78, "Main process")
    rect(198, 65, 15, 15, other)
    text(222, 78, "Other process")
    dot(383, 72)
    text(397, 78, "Both frozen at sample")
    text(986, 78, "100% = one CPU core", 16, muted, 400, "end")
    text(32, 117, "Wait", 16, muted, 600)
    text(986, 117, "Mean CPU", 16, muted, 600, "end")
    x0, scale = 160, 3.45
    for sec in range(0, 201, 40):
        x = x0 + sec * scale
        text(x, 117, f"{sec} s", 15, muted, 400, "middle")
    peak = max(sum(cpu(a, b)) for rows in groups.values() for a, b in zip(rows, rows[1:]))
    if peak > 100:
        raise ValueError("Increase axis range for this dataset")
    for i, (label, rows) in enumerate(groups.items()):
        base = 213 + i * 118
        end = x0 + scale * rows[-1][0] / 1000
        rect(x0, base - 80, end - x0, 80, "#e7eff5")
        for sec in range(0, 201, 40):
            rect(x0 + sec * scale, base - 80, 1, 81, grid)
        text(32, base - 37, label + "   " + str(GROUPS[label][0]) + " s", 19, ink, 600)
        text(32, base - 12, f"{rows[-1][0]/1000:.1f} s run", 14, muted)
        text(986, base - 30, f"{sum(cpu(rows[0], rows[-1])):.2f}%", 24, ink, 700, "end")
        for a, b in zip(rows, rows[1:]):
            m, o = cpu(a, b)
            width = (b[0] - a[0]) * scale / 1000 - 1.3
            left = x0 + a[0] * scale / 1000 + 0.65
            if m:
                rect(left, base - m * .8, width, m * .8, main)
            if o:
                rect(left, base - (m+o) * .8, width, o * .8, other)
        for ms, _, _, mf, of in rows:
            if mf and of:
                dot(x0 + ms * scale / 1000, base + 11)
        rect(x0, base, end - x0, 1, grid)
    text(32, 612, "Each row starts at its first observation. A sampled about every 15 s. B, C and D sampled about every 5 s.", 16, muted)
    text(32, 638, "D follows the return to 120 s. Earlier timers can still fire. These runs do not measure battery life or frame rate.", 16, muted)
    return "\n".join(lines + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="Regenerate docs/player-idle.svg")
    groups = read()
    svg = figure(groups)
    if cli.parse_args().write:
        DEST.write_text(svg, encoding="utf-8", newline="\n")
    if DEST.read_text(encoding="utf-8") != svg:
        raise SystemExit("Chart does not match data")
    for name, points in groups.items():
        m, o = cpu(points[0], points[-1])
        print(f"{name} | {points[-1][0]/1000:.3f} s | {m:.3f} + {o:.3f} | {m+o:.3f}%")
