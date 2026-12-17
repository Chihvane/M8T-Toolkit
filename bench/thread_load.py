"""Read-only M8T check. Sample one sleeping player's main process for about 30 seconds."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import re
import sys
import time

from cache_window import IDENTITY, PLAYERS
from frames import Invalid, find_adb, read_device, require
from player_idle import choose


# Reject ambiguous pidof results. Discard thread names on the player and read each
# birth tick on both sides of schedstat. A worker can vanish during either read.
READ = r"""set -e
set -o pipefail
package=PLAYER
root=$(pidof "$package")
case "$root" in ''|*[!0-9]*) exit 1;; esac
header() {
    [ "$root" = "$(pidof "$package")" ] || exit 1
    dumpsys power | awk '/mWakefulness=/ {if ($1=="mWakefulness=Asleep") print "asleep"}'
    awk '/^Uid:/ && $2~/^[0-9]+$/{print "uid",$2}' "/proc/$root/status"
}
process() {
    awk -v pid="$root" '$1==pid && sub(/^[0-9]+ \(.*\) /,"") &&
        $20~/^[0-9]+$/ && $12~/^[0-9]+$/ && $13~/^[0-9]+$/ {
        printf "proc %s %s %.0f\n",pid,$20,$12+$13}' "/proc/$root/stat"
}
header
awk '{print "up",$1}' /proc/uptime
process
awk '
    function birth(path, tid,    line, ok, fields) {
        ok=(getline line < path)
        close(path)
        if (ok!=1 || line !~ ("^" tid " [(]")) return ""
        if (!sub(/^[0-9]+ \(.*\) /,"",line)) return ""
        split(line,fields," ")
        return fields[20]~/^[0-9]+$/ ? fields[20] : ""
    }
    BEGIN {
        for (i=1; i<ARGC; i++) {
            stat=ARGV[i]
            n=split(stat,parts,"/")
            tid=parts[n-1]
            if (tid !~ /^[0-9]+$/) continue
            before=birth(stat,tid)
            if (before=="") continue
            sched=stat
            sub(/\/stat$/,"/schedstat",sched)
            ok=(getline row < sched)
            close(sched)
            if (ok!=1 || row !~ /^[0-9]+ [0-9]+ [0-9]+$/) continue
            if (before!=birth(stat,tid)) continue
            split(row,fields," ")
            printf "thread %s %s %s %s\n",tid,before,fields[1],fields[3]
        }
        exit
    }' /proc/"$root"/task/*/stat 2>/dev/null
process
awk '{print "up",$1}' /proc/uptime
header
echo complete"""


@dataclass(frozen=True)
class Sample:
    # Keep midpoint time in integer milliseconds to compare exact band endpoints.
    ms: int
    identity: tuple[int, int, int]  # PID, UID, process birth tick
    ticks: float
    threads: dict[int, tuple[int, int, int]]  # TID -> birth tick, CPU ns, dispatches


def parse(text):
    rows = text.strip().splitlines()
    require(10 <= len(rows) <= 4105 and rows[-1] == "complete", "读取未完成，请确认应用仍在运行。")
    require(rows[0] == rows[-3] == "asleep", "请保持播放器熄屏，再重新采样。")
    uid = re.fullmatch(r"uid ([0-9]{1,6})", rows[1])
    require(uid and rows[1] == rows[-2] and 10000 <= int(uid[1]) < 100000, "主用户应用身份不符。")

    def uptime(row):
        m = re.fullmatch(r"up ([0-9]{1,10})\.([0-9]{2})", row)
        require(m, "设备时钟不可用。")
        return 1000 * int(m[1]) + 10 * int(m[2])

    start, end = uptime(rows[2]), uptime(rows[-4])
    require(0 <= end - start <= 2000, "采样耗时异常。")

    def numbers(prefix, count, row):
        m = re.fullmatch(prefix + r" ([0-9]{1,20})" * count, row)
        require(m, "读取的计数格式异常。")
        return tuple(map(int, m.groups()))

    pid, born, ticks = numbers("proc", 3, rows[3])
    last, birth, final = numbers("proc", 3, rows[-5])
    require(pid == last > 0 and born == birth > 0 and ticks <= final, "主进程或计数已改变。")
    threads = {}
    for row in rows[4:-5]:
        tid, created, cpu, runs = numbers("thread", 4, row)
        require(tid > 0 and created >= born and tid not in threads, "线程身份异常。")
        threads[tid] = (created, cpu, runs)
    require(pid in threads and threads[pid][0] == born, "主线程计数不可用。")
    return Sample((start + end) // 2, (pid, int(uid[1]), born), (ticks + final) / 2, threads)


def compare(a, b):
    require(a.identity == b.identity and b.ticks >= a.ticks, "主进程已改变或计数回退。")
    ms = b.ms - a.ms
    require(10000 <= ms <= 20000, "两次采样间隔异常，请重试。")
    rates = {}
    for tid in a.threads.keys() & b.threads.keys():
        born, cpu, runs = a.threads[tid]
        new, end, total = b.threads[tid]
        if new != born:
            continue
        require(cpu <= end and runs <= total, "同一线程的计数回退。")
        rates[tid] = (total - runs) * 1000 / ms
    return rates


def summary(points, hz):
    require(len(points) == 3 and 0 < hz < 100000, "需要三个有效采样点和设备时钟频率。")
    a, b, c = points
    first, second = compare(a, b), compare(b, c)
    main = a.identity[0]
    workers = first.keys() & second.keys() - {main}
    band = [t for t in workers if 90 <= first[t] <= 110 and 90 <= second[t] <= 110]
    seconds = (c.ms - a.ms) / 1000
    process = (c.ticks - a.ticks) * 100 / hz / seconds

    def totals(ids):
        cpu = sum(c.threads[t][1] - a.threads[t][1] for t in ids)
        runs = sum(c.threads[t][2] - a.threads[t][2] for t in ids)
        return f"单核 {cpu / 1e7 / seconds:.2f}%  调度 {runs / seconds:.1f} 次/秒"

    return (f"{seconds:.2f} 秒内主进程平均占单核 {process:.2f}%（不含独立服务进程）\n"
            f"其中主线程  {totals([main])}\n"
            f"可连续比对的其他线程共 {len(workers)} 条。两个区间都在每秒 90–110 次内的有 "
            f"{len(band)} 条，合计{totals(band)}。\n"
            "进程总量已包含上述线程。调度次数无法单独证明存在定时轮询，也无法判断卡顿或耗电原因。")


def run(read, pkg):
    require(pkg in PLAYERS, "不支持的应用。")
    hw = read(IDENTITY).strip().splitlines()
    require(len(hw) == 6 and hw[:5] == ["Shanling M8T", "Shanling_M8T", "33", "1.76", "0"]
            and re.fullmatch(r"[1-9][0-9]{0,4}", hw[5]), "请确认是 M8T 1.76 主用户。")
    cmd = READ.replace("PLAYER", pkg)
    print(PLAYERS[pkg], "请先停播并熄屏。只读采样约 30 秒，期间保持设备空闲。", flush=True)
    start = time.monotonic()
    points = [parse(read(cmd))]
    for t in (15, 30):
        time.sleep(max(0, start + t - time.monotonic()))
        points.append(parse(read(cmd)))
        if t == 15:
            compare(*points)
    result = summary(points, int(hw[5]))
    print(result)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("package", nargs="?", choices=sorted(PLAYERS), help="Omit for a menu")
    cli.add_argument("--adb")
    args = cli.parse_args()
    try:
        target = args.package or choose()
        if target is None:
            sys.exit(0)
        adb = find_adb(args.adb)
        run(lambda command: read_device(adb, command), target)
    except (Invalid, OSError, EOFError, KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc, Invalid) else "读取中止，请检查 USB 调试和终端。")
        sys.exit(1)
