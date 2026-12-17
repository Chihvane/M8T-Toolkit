"""Read the selected app's recent first displays on an M8T. Python 3.10+."""
from __future__ import annotations

import argparse
import re
import sys
from statistics import median

from frames import Invalid, find_adb, read_device, require
from system_report import APPS

TARGETS = {**APPS, "org.m8tcommunity.smooth": "M8T Toolkit"}
DEVICE = ("getprop ro.product.model; getprop ro.product.device; getprop ro.build.version.sdk; "
          "getprop ro.build.display.id; cmd activity get-current-user")
# The event log stays on the player. Emit only relative time, event kind and
# a per-read process number or display duration. No raw lines, PID or activity.
FILTER = r"""s=$(pidof system_server)
case "$s" in ''|*[!0-9]*) exit 1;; esac
logcat -d -b events -v epoch -s am_proc_start:I am_proc_bound:I wm_activity_launch_time:I 2>/dev/null |
awk -v server="$s" -v pkg="@TARGET@" '
$2==server && $4=="I" && $1~/^[0-9]+\.[0-9][0-9][0-9]$/ && $6~/^\[0,/ {
    n=split(substr($6,2),f,",")
    type=""
    if ($5=="am_proc_start:" && n>=5 && f[4]==pkg && f[2]~/^[0-9]+$/) {
        type=(f[5]~/^(next-top-activity|top-activity|activity)$/ ? "S" : "X")
        value=ids[f[2]]=++serial
    }
    if ($5=="am_proc_bound:" && n==3 && f[3]==(pkg "]") && f[2]~/^[0-9]+$/) {
        type="B"
        value=ids[f[2]]+0
    }
    if ($5=="wm_activity_launch_time:" && n==4 && index(f[3],pkg "/")==1 && f[4]~/^[0-9]+\]$/) {
        type="D"
        value=substr(f[4],1,length(f[4])-1)
    }
    if (type!="") {
        split($1,t,"[.]")
        ms=t[1]*1000+t[2]
        if (!base) base=ms
        printf "%.0f %s %.0f\n",ms-base,type,value
    }
}' | tail -n 240"""


def command(pkg):
    require(pkg in TARGETS and re.fullmatch(r'[a-zA-Z0-9_.]+', pkg), '应用不在列表内')
    return FILTER.replace('@TARGET@', pkg)


def parse(text):
    """Associate only a unique, ordered process start and bind within one display window."""
    lines = text.strip().splitlines()
    require(len(lines) <= 240, '记录过多')
    previous = -1
    last_display = None
    boundary = None
    pending = []
    out = []
    for line in lines:
        row = re.fullmatch(r'(\d{1,13}) ([SXBD]) (\d{1,9})', line)
        require(row, '事件格式异常，未生成结果')
        now, kind, value = int(row[1]), row[2], int(row[3])
        require(now >= previous, '时钟回退，未生成结果')
        if boundary is None:
            boundary = now
        previous = now
        if kind != 'D':
            pending.append((now, kind, value))
            continue
        require(0 <= value <= 600000, '显示时间超出范围')
        start = now - value
        overlap = last_display is not None and start <= last_display
        cut = len(lines) == 240 and start <= boundary
        last_display = now
        window = [event for event in pending if event[0] >= start]
        pending.clear()
        gap = None
        if (not overlap and not cut and len(window) == 2
                and window[0][1] == 'S' and window[1][1] == 'B'
                and window[0][2] == window[1][2] > 0):
            gap = window[1][0] - window[0][0]
        out.append((value, gap))
    return out


def report(read, pkg):
    cmd = command(pkg)
    require(read(DEVICE).strip().splitlines() == ['Shanling M8T', 'Shanling_M8T', '33', '1.76', '0'],
            '请确认 M8T 1.76、Android 13 与主用户')
    return parse(read(cmd))


def render(pkg, rows):
    if not rows:
        return TARGETS[pkg] + '　没有可用的首次显示记录。日志可能已轮转或受限。'
    lines = [TARGETS[pkg] + '　按新到旧，最多显示 12 条',
             '页面首次显示 ms | 同包时间窗内有主进程启动及绑定事件 | 事件间隔 ms']
    for duration, gap in reversed(rows[-12:]):
        lines.append(f'{duration} | ' + ('未确认 | —' if gap is None else f'有 | {gap}'))
    recent = [duration for duration, gap in rows[-12:] if gap is not None]
    if len(recent) >= 3:
        lines.append(f'表内匹配到新进程的 {len(recent)} 条首次显示耗时中位数为 {median(recent):g} ms。')
    lines.append('可能包含不同页面。按时间关联不能确认冷、热启动。首次显示不代表可操作，事件间隔不能当作创建进程耗时。')
    return '\n'.join(lines)


def choose(ask=input, show=print):
    packages = list(TARGETS)
    show("选择一个应用查看已有记录，不会打开应用。按回车取消。")
    for index, pkg in enumerate(packages, 1):
        show(f"{index:2}  {TARGETS[pkg]}")
    answer = ask("请输入编号  ").strip()
    if not answer:
        return None
    require(answer in {str(i) for i in range(1, len(packages) + 1)}, "编号无效，未连接设备。")
    return packages[int(answer) - 1]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('package', nargs='?', choices=sorted(TARGETS),
                     help='Omit to choose from the menu')
    cli.add_argument('--adb', help='Path to the official adb binary')
    args = cli.parse_args()
    pkg = args.package or choose()
    if pkg is None:
        return
    adb = find_adb(args.adb)
    print(render(pkg, report(lambda c: read_device(adb, c), pkg)))


if __name__ == '__main__':
    try:
        main()
    except (Invalid, EOFError, OSError, KeyboardInterrupt) as exc:
        print(str(exc) if isinstance(exc, Invalid) else '读取中止。请检查 USB 调试授权和终端。')
        sys.exit(1)
