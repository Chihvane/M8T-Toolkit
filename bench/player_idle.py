"""Observe one M8T player's main process and same-UID colon subprocesses after playback."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import re
import sys
import time
from cache_window import IDENTITY, PLAYERS
from frames import Invalid, find_adb, read_device, require

# Filter on the player. No media, activity, service or track names are returned.
READ = r"""set -e
set -o pipefail
package=PLAYER
root=$(pidof "$package")
case "$root" in ''|*[!0-9]*) exit 1;; esac
uid=$(awk '/^Uid:/{print $2}' "/proc/$root/status")
case "$uid" in ''|*[!0-9]*) exit 1;; esac
members() {
    ps -A -o PID,NAME | awk -v p="$package" '$2==p || index($2,p ":")==1 {print $1}' | sort -n
}
before=$(members)
echo "root $root $uid"
awk '{print "up",$1}' /proc/uptime
for pid in $before; do
    case "$pid" in ''|*[!0-9]*) exit 1;; esac
    [ "$(awk '/^Uid:/{print $2}' "/proc/$pid/status")" = "$uid" ] || exit 1
    proc="/proc/$pid/stat"
    read_stat() {
        awk '{sub(/^[0-9]+ \(.*\) /,""); print $20,$12+$13}' "$proc"
    }
    t=$(read_stat)
    frozen=$(awk '$1=="frozen"{print $2}' "/sys/fs/cgroup/uid_$uid/pid_$pid/cgroup.events")
    again=$(read_stat)
    [ "${t%% *}" = "${again%% *}" ] || exit 1
    echo "proc $pid $t $frozen"
done
cmd activity get-uid-state "$uid"
dumpsys activity services "$package" | awk '
    /^ACTIVITY MANAGER SERVICES/ {ok=1}
    /^  \* ServiceRecord/ {seen=1; records++}
    /^[ \t]+isForeground=true([ \t]|$)/ && seen {n++; seen=0}
    /^[ \t]*\(nothing\)[ \t]*$/ {empty=1}
    /DUMP TIMEOUT|DUMP OF SERVICE .* FAILED|Permission Denial/ {bad=1}
    END {if(ok && !bad && (records || empty)) print "fg",n+0}'
dumpsys power | awk '/mWakefulness=/ {split($1,a,"="); print "screen",a[2]}'
[ "$root" = "$(pidof "$package")" ] && [ "$before" = "$(members)" ] || exit 1
echo complete"""


@dataclass(frozen=True)
class Sample:
    up: float
    root: int
    uid: int
    # pid -> start tick, user+kernel ticks, kernel frozen flag
    procs: dict[int, tuple[int, int, int]]
    state: str
    fg: int
    screen: str


def parse(text):
    lines = text.strip().splitlines()
    require(7 <= len(lines) <= 70 and lines[-1] == "complete", "采样中断或应用未运行")
    header = re.fullmatch(r"root (\d+) (\d+)", lines[0])
    uptime = re.fullmatch(r"up (\d+\.\d+)", lines[1])
    state = re.fullmatch(r"\d+ \(([A-Z_]+)\)", lines[-4])
    fg = re.fullmatch(r"fg (\d+)", lines[-3])
    screen = re.fullmatch(r"screen (Awake|Asleep|Dreaming|Dozing)", lines[-2])
    require(header and uptime and state and fg and screen, "状态不完整")
    root, uid = map(int, header.groups())
    require(root > 0 and 10000 <= uid < 100000, "仅支持主用户应用")
    procs = {}
    for line in lines[2:-4]:
        m = re.fullmatch(r"proc (\d+) (\d+) (\d+) ([01])", line)
        require(m, "无法读取计数或冻结状态")
        pid, born, ticks, frozen = map(int, m.groups())
        require(pid > 0 and born > 0 and pid not in procs, "标识重复或无效")
        procs[pid] = (born, ticks, frozen)
    require(root in procs, "缺少主进程")
    return Sample(float(uptime[1]), root, uid, procs, state[1], int(fg[1]), screen[1])


def change(a, b, hz):
    seconds = b.up - a.up
    require(1 <= seconds <= 120 and hz > 0, "计时异常")
    require((a.root, a.uid) == (b.root, b.uid) and a.procs.keys() == b.procs.keys(),
            "进程集合改变，停止计算，请重新采样")
    main = other = 0
    for pid, (born, ticks, _) in a.procs.items():
        new, end, _ = b.procs[pid]
        require(new == born and end >= ticks, "进程重建或计数回退")
        if pid == a.root:
            main = end - ticks
        else:
            other += end - ticks
    factor = 100 / hz / seconds
    return main * factor, other * factor


def describe(s):
    frozen = sum(p[2] for p in s.procs.values())
    return (f"{s.screen}  {s.state}  前台服务 {s.fg}  "
            f"主进程冻结 {s.procs[s.root][2]}  冻结总数 {frozen}/{len(s.procs)}")


def choose(ask=input, show=print):
    packages = tuple(PLAYERS)
    show("选择已在运行的播放器。仅观察后台状态，按回车取消。")
    for i, package in enumerate(packages, 1):
        show(f"{i:2}  {PLAYERS[package]}")
    answer = ask("请输入编号  ").strip()
    if not answer:
        return None
    require(answer in {str(i) for i in range(1, len(packages)+1)}, "编号无效，未连接设备。")
    return packages[int(answer)-1]


def summary(points, hz):
    # Weight by actual uptime differences, even when a USB read takes longer.
    require(len(points) >= 2, "采样点不足")
    elapsed = points[-1].up - points[0].up
    main = other = 0.0
    for a, b in zip(points, points[1:]):
        m, o = change(a, b, hz)
        main += m * (b.up - a.up)
        other += o * (b.up - a.up)
    frozen = sum(all(row[2] for row in p.procs.values()) for p in points)
    return (f"全程 {elapsed:.1f}s  主进程 {main/elapsed:.2f}%  其他进程 {other/elapsed:.2f}%  "
            f"合计 {(main+other)/elapsed:.2f}%  全部冻结的采样点 {frozen}/{len(points)}")


def run(read, pkg, seconds):
    require(pkg in PLAYERS and 15 <= seconds <= 660 and seconds % 15 == 0, "不支持的应用或时长")
    hardware = read(IDENTITY).strip().splitlines()
    require(len(hardware) == 6 and hardware[:5] == ['Shanling M8T','Shanling_M8T','33','1.76','0']
            and hardware[5].isdigit() and 0 < int(hardware[5]) < 100000, "请确认 M8T 1.76 主用户")
    hz = int(hardware[5])
    cmd = READ.replace('PLAYER', pkg)
    prev = parse(read(cmd))
    points = [prev]
    print(PLAYERS[pkg], "状态取自采样点，CPU 是上一段时间的单核折算均值。前台服务数不能确定是否在播放。", flush=True)
    print(describe(prev), flush=True)
    start = time.monotonic()
    for t in range(15, seconds + 1, 15):
        time.sleep(max(0, start+t-time.monotonic()))
        point = parse(read(cmd))
        main, other = change(prev, point, hz)
        mark = "状态变化  " if describe(prev) != describe(point) else ""
        print(f"{time.monotonic()-start:.1f}s  {mark}{describe(point)}  区间主进程 {main:.2f}%  "
              f"其他进程 {other:.2f}%  合计 {main+other:.2f}%", flush=True)
        points.append(point)
        prev = point
    print(summary(points, hz))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('package', nargs='?', choices=sorted(PLAYERS), help='Omit for a menu')
    cli.add_argument('--seconds', type=int, default=240, help='15 to 660 seconds, multiples of 15')
    cli.add_argument('--adb')
    args = cli.parse_args()
    try:
        target = args.package or choose()
        if target is None:
            sys.exit(0)
        adb = find_adb(args.adb)
        run(lambda command: read_device(adb, command), target, args.seconds)
    except (Invalid, OSError, EOFError, KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc, Invalid) else '读取中止，请检查 USB 调试和终端。')
        sys.exit(1)
