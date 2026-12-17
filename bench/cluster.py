"""Read one M8T main thread's scheduling counters around an optional scroll check."""
from __future__ import annotations

from dataclasses import dataclass
import re

from frames import require
from system_report import APPS


# Stock M8T 1.76, kHz. Check the whole layout before subtracting per-bin ticks.
POLICIES = (
    ("cpu0", (300000, 614400, 864000, 1017600, 1305600, 1420800, 1612800, 1804800)),
    ("cpu4", (300000, 652800, 902400, 1056000, 1401600, 1536000, 1804800, 2016000)),
)

# Keep process and thread names on the device. Match PID and birth tick across
# both ends of each read, even if the foreground process happens to restart.
READ = r"""set -e
pkg=PACKAGE
pid=THREAD
dir="/proc/$pid/task/$pid"
identity() {
    [ "$(pidof "$pkg")" = "$pid" ] || exit 1
    awk '/^Uid:/{print "uid",$2}' "$dir/status"
    awk -v pid="$pid" '$1==pid && sub(/^[0-9]+ \(.*\) /,"") && $20~/^[0-9]+$/ {
        print "born",$20}' "$dir/stat"
}
identity
cat "$dir/schedstat"
cat "$dir/time_in_state"
identity
echo complete"""


@dataclass(frozen=True)
class Sample:
    identity: tuple[str, int, int, int]
    sched: tuple[int, int, int]
    ticks: tuple[int, ...]


def sample(read, package, pid):
    require(type(package) is str and package in APPS and type(pid) is int and 0 < pid < 2**31,
            "应用或主线程标识无效")
    rows = read(READ.replace("PACKAGE", package).replace("THREAD", str(pid))).strip().splitlines()
    require(len(rows) == 24 and rows[-1] == "complete", "主线程采样不完整")
    uid = re.fullmatch(r"uid ([0-9]{1,6})", rows[0])
    born = re.fullmatch(r"born ([0-9]{1,20})", rows[1])
    require(uid and born and rows[:2] == rows[-3:-1] and int(born[1]) > 0,
            "主线程在采样中发生变化")
    user = int(uid[1])
    require(10000 <= user < 100000 or user == 1000 and package.startswith("com.android."),
            "主用户应用身份不符")
    require(re.fullmatch(r"[0-9]{1,20}(?:[ \t]+[0-9]{1,20}){2}", rows[2].strip()),
            "主线程运行计数不可用")
    sched = tuple(map(int, rows[2].split()))
    bins = []
    it = iter(rows[3:-3])
    for name, frequencies in POLICIES:
        require(next(it).strip() == name, "CPU 分簇不符")
        for frequency in frequencies:
            m = re.fullmatch(r"([0-9]{1,8})[ \t]+([0-9]{1,20})", next(it).strip())
            require(m and int(m[1]) == frequency, "CPU 频率表不符")
            bins.append(int(m[2]))
    return Sample((package, pid, user, int(born[1])), sched, tuple(bins))


def summary(before, after):
    require(before.identity == after.identity, "主线程已更换")
    delta = [b - a for a, b in zip(before.ticks, after.ticks)]
    run, wait, switches = (b - a for a, b in zip(before.sched, after.sched))
    require(min(run, wait, switches, *delta) >= 0, "主线程计数回退")
    little, big = sum(delta[:8]), sum(delta[8:])
    # One tick per frequency bin can be lost or gained through truncation.
    # Suppress ratios when the entire window is shorter than the bin count.
    total = little + big
    ratio = f"大核约占计数的 {100 * big / total:.1f}%" if total >= 16 else "计数太少，省略占比"
    return (f"采样窗口内主线程运行 {run / 1e6:.2f} ms，等待调度 {wait / 1e6:.2f} ms。"
            f"小核 {little} tick，大核 {big} tick，{ratio}。"
            "各频档计数有取整误差，零值也可能包含短暂运行。统计覆盖整个采样窗口，不限于前 41 帧。")
