"""Read-only, overlapping 30-second thread checks for active M8T players."""
import argparse
import re
import sys
import time

from cache_window import IDENTITY, PLAYERS
from frames import Invalid, find_adb, read_device, require
from thread_load import READ, compare, parse, summary


# Fixed positional results. Only pidof status 1 with no output means absent.
# A partial list, ambiguous PID or any screen transition at a check aborts the scan.
PACKAGES = tuple(PLAYERS)
DISCOVER = r"""set -e
set -o pipefail
screen() {
    dumpsys power | awk '/mWakefulness=/ {if ($1=="mWakefulness=Asleep") print "asleep"; else exit 1}'
}
screen
for package in PACKAGES; do
    if pid=$(pidof "$package"); then
        case "$pid" in ''|*[!0-9]*) exit 1;; esac
        echo "active $pid"
    else
        [ "$?" -eq 1 ] && [ -z "$pid" ] || exit 1
        echo absent
    fi
done
screen
echo complete""".replace("PACKAGES", " ".join(PACKAGES))


def active(text):
    rows = text.strip().splitlines()
    require(len(rows) == len(PACKAGES) + 3 and rows[0] == "asleep"
            and rows[-2:] == ["asleep", "complete"], "请保持熄屏，并确认设备状态可读取。")
    found = {}
    for pkg, row in zip(PACKAGES, rows[1:-2]):
        if row == "absent":
            continue
        match = re.fullmatch(r"active ([1-9][0-9]{0,9})", row)
        require(match and int(match[1]) not in found.values(), "主进程身份不明确，请重试。")
        found[pkg] = int(match[1])
    return found


def run(read):
    hw = read(IDENTITY).strip().splitlines()
    require(len(hw) == 6 and hw[:5] == ["Shanling M8T", "Shanling_M8T", "33", "1.76", "0"]
            and re.fullmatch(r"[1-9][0-9]{0,4}", hw[5]), "仅支持 M8T 1.76 主用户。")
    initial = active(read(DISCOVER))
    if not initial:
        return "没有检测到可采样的播放器主进程。"

    points = {pkg: [] for pkg in initial}
    changed = "采样期间主进程发生变化，未生成结果。请在状态稳定后重试。"
    start = time.monotonic()
    for offset in (0, 15, 30):
        if offset:
            time.sleep(max(0, start + offset - time.monotonic()))
            require(active(read(DISCOVER)) == initial, changed)
        # Interleave players. The device timestamps in each player's three
        # samples, not host sleep durations, determine its two interval lengths.
        for pkg, pid in initial.items():
            sample = parse(read(READ.replace("PLAYER", pkg)))
            require(sample.identity[0] == pid, changed)
            if points[pkg]:
                compare(points[pkg][-1], sample)
            points[pkg].append(sample)
    require(active(read(DISCOVER)) == initial, changed)
    require(read(IDENTITY).strip().splitlines() == hw, "采样期间设备或用户状态改变。")
    return "\n\n".join(PLAYERS[pkg] + "\n" + summary(samples, int(hw[5]))
                       for pkg, samples in points.items())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb")
    args = parser.parse_args()
    try:
        adb = find_adb(args.adb)
        print("请先停播并熄屏。约 30 秒内将逐轮读取正在运行的播放器主进程。", flush=True)
        print(run(lambda command: read_device(adb, command)))
    except (Invalid, OSError, EOFError, KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc, Invalid) else "读取中止，请检查 USB 调试和终端。")
        sys.exit(1)
